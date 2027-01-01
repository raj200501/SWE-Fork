"""Typed API failures and the 429 body parser.

The kind of a 429 decides everything that follows: a per-minute limit is worth waiting
out, a per-day limit is not, and a quota that is not labelled FreeTier means the key may
belong to a billed project, so all collection must stop.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class QuotaKind(StrEnum):
    PER_DAY = "per_day"            # Stop this model until midnight Pacific.
    PER_MINUTE = "per_minute"      # Wait, then retry.
    NO_FREE_QUOTA = "no_free_quota"  # limit: 0, so the model is not offered on this key.
    NOT_FREE_TIER = "not_free_tier"  # Tripwire: halt every model.
    UNLABELLED = "unlabelled"      # No quota id, such as shared-capacity throttling.


@dataclass(frozen=True)
class QuotaVerdict:
    kind: QuotaKind
    quota_ids: tuple[str, ...] = ()
    limit: int | None = None
    retry_after: float | None = None
    message: str = ""

    @property
    def by_tokens(self) -> bool:
        """Too many input tokens in this minute, not too many requests."""
        return self.kind is QuotaKind.PER_MINUTE and any("token" in quota.lower() for quota in self.quota_ids)


class GeminiError(RuntimeError):
    """Base class for every failure raised by the client."""


class GuardViolation(GeminiError):
    """The free-tier guard refused a request before it was sent."""


class PaidTierSuspected(GeminiError):
    """Something suggests that calls could be billed. Nothing may be sent afterwards."""


class UnexpectedModelServed(GeminiError):
    """The response came from a different model than requested (silent reroute)."""


class DailyQuotaExhausted(GeminiError):
    def __init__(self, model: str, verdict: QuotaVerdict) -> None:
        super().__init__(f"{model}: free-tier daily quota used up (limit {verdict.limit})")
        self.model, self.verdict = model, verdict


class NoFreeQuota(GeminiError):
    def __init__(self, model: str, verdict: QuotaVerdict) -> None:
        super().__init__(f"{model}: no free-tier quota on this key (limit 0)")
        self.model, self.verdict = model, verdict


class ServiceUnavailable(GeminiError):
    """Transient errors continued past the retry budget."""


class AccessRefused(ServiceUnavailable):
    """The service refuses this key, place or model. Not the turn's fault, so it waits like in an outage."""


class Interrupted(GeminiError):
    """The operator asked for a stop. Raised between requests, so nothing is lost."""


class BadRequest(GeminiError):
    """A 4xx that retrying cannot fix. This is a harness defect, not an agent failure."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"HTTP {status}: {message}")
        self.status = status


class PromptTooLarge(GeminiError):
    """The conversation alone exceeds the free input tokens per minute, so it can never be sent."""


class AttemptCapReached(GeminiError):
    """The per-attempt request or token cap was reached."""


@dataclass
class _Found:
    violations: list[dict[str, Any]] = field(default_factory=list)
    retry_after: float | None = None


def _seconds(text: str) -> float | None:
    match = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*s\s*", text)
    return float(match.group(1)) if match else None


def _collect(body: dict[str, Any]) -> _Found:
    found = _Found()
    for detail in body.get("error", {}).get("details", []) or []:
        kind = str(detail.get("@type", ""))
        if kind.endswith("QuotaFailure"):
            found.violations.extend(detail.get("violations", []) or [])
        elif kind.endswith("RetryInfo"):
            found.retry_after = _seconds(str(detail.get("retryDelay", "")))
    return found


def parse_429(raw: str) -> QuotaVerdict:
    """Classify a 429 body. Never raises: an unreadable body is UNLABELLED."""
    try:
        body = json.loads(raw)
        if isinstance(body, list):  # The streaming endpoint wraps errors in a list.
            body = body[0] if body else {}
        found = _collect(body)
        message = str(body.get("error", {}).get("message", ""))
    except (ValueError, AttributeError, TypeError, KeyError):
        return QuotaVerdict(QuotaKind.UNLABELLED, message=raw[:300])

    ids = tuple(str(v.get("quotaId", "")) for v in found.violations if v.get("quotaId"))
    limits = [int(v["quotaValue"]) for v in found.violations if str(v.get("quotaValue", "")).isdigit()]
    if not limits:
        limits = [int(n) for n in re.findall(r"limit:\s*(\d+)", message)]
    limit = min(limits) if limits else None
    wait = found.retry_after
    if wait is None and (match := re.search(r"retry in ([0-9.]+)\s*s", message)):
        wait = float(match.group(1).rstrip("."))

    def verdict(kind: QuotaKind) -> QuotaVerdict:
        return QuotaVerdict(kind, ids, limit, wait, message[:500])

    # Without an id, what the quota measures tells the tier: generate_content_free_tier_requests, for example.
    names = ids or [str(v["quotaMetric"]) for v in found.violations if v.get("quotaMetric")] or re.findall(
        r"metric:\s*([\w./-]+)", message)
    if any("freetier" not in re.sub(r"[^a-z]", "", name.lower()) for name in names):
        return verdict(QuotaKind.NOT_FREE_TIER)
    if limit == 0:
        return verdict(QuotaKind.NO_FREE_QUOTA)
    if any("perday" in quota.lower() for quota in ids):
        return verdict(QuotaKind.PER_DAY)
    if any("perminute" in quota.lower() for quota in ids):
        return verdict(QuotaKind.PER_MINUTE)
    return verdict(QuotaKind.UNLABELLED)
