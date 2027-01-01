"""Minimal stateless client for models/{id}:generateContent, standard library only.

The stateless API is a deliberate choice. A checkpoint then contains the entire
conversation, including thought signatures, so a fork is an exact copy of local state
and never depends on anything kept on the server.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import random
import re
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from typing import Any

from swefork.llm.costs import CallRecord, CostLedger
from swefork.llm.errors import (
    AccessRefused,
    AttemptCapReached,
    BadRequest,
    DailyQuotaExhausted,
    Interrupted,
    NoFreeQuota,
    PaidTierSuspected,
    PromptTooLarge,
    QuotaKind,
    QuotaVerdict,
    ServiceUnavailable,
    UnexpectedModelServed,
    parse_429,
)
from swefork.llm.guard import ApiKey, FreeTierGuard
from swefork.llm.models import ModelSpec, list_price_usd, require_allowed, served_as_requested
from swefork.llm.pacing import Pacer, Slot, backoff_delay
from swefork.util.clock import iso, quota_day, utc_now
from swefork.util.redact import redact

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
MAX_RESPONSE_BYTES = 32 * 1024 * 1024
MAX_REFUSALS = 30  # By the limit of tokens per minute, for one request. More than that are treated like failures.

# How the service words a 400 that is about the key or the place and not about the request.
_ABOUT_ACCESS = re.compile(r"API_KEY_INVALID|API key|location|FAILED_PRECONDITION")

# (status, body text); status 0 means that the connection failed or the answer broke off.
Transport = Callable[[str, bytes | None, ApiKey, float], tuple[int, str]]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any) -> None:
        """A redirect would take the key to another address. So it is an error like any other."""


@cache
def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(_NoRedirect)


def http_transport(url: str, body: bytes | None, key: ApiKey, timeout: float) -> tuple[int, str]:
    """Send one request. The key travels only in a header, never in the URL and never to another address."""
    request = urllib.request.Request(url, data=body, method="POST" if body is not None else "GET")
    request.add_header("x-goog-api-key", key.reveal())
    if body is not None:
        request.add_header("Content-Type", "application/json")
    try:
        try:
            with _opener().open(request, timeout=timeout) as response:
                return response.status, response.read(MAX_RESPONSE_BYTES).decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            return error.code, error.read(MAX_RESPONSE_BYTES).decode("utf-8", "replace")
    except (OSError, http.client.HTTPException) as error:
        return 0, f"{type(error).__name__}: {error}"


def _parsed(text: str) -> dict[str, Any] | None:
    """The reply, or None if it arrived damaged."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


@dataclass
class AttemptBudget:
    """Hard per-attempt caps. They make a runaway tool loop impossible."""

    max_requests: int
    max_total_tokens: int
    requests: int = 0
    total_tokens: int = 0

    def require_room(self) -> None:
        if self.requests >= self.max_requests:
            raise AttemptCapReached(f"request cap of {self.max_requests} reached")
        if self.total_tokens >= self.max_total_tokens:
            raise AttemptCapReached(f"token cap of {self.max_total_tokens} reached")


@dataclass(frozen=True)
class Reply:
    content: dict[str, Any]  # The model turn exactly as received; it must be echoed unchanged.
    finish_reason: str
    model_version: str
    usage: dict[str, int]
    latency_ms: int

    @property
    def function_calls(self) -> list[dict[str, Any]]:
        return [p["functionCall"] for p in self.content.get("parts", []) if "functionCall" in p]

    @property
    def text(self) -> str:
        return "".join(p.get("text", "") for p in self.content.get("parts", []) if not p.get("thought"))


@dataclass
class GeminiClient:
    guard: FreeTierGuard
    ledger: CostLedger
    transport: Transport = http_transport
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    max_transient_retries: int = 6
    stop: threading.Event = field(default_factory=threading.Event)  # Once set, no further request leaves.
    rng: random.Random = field(default_factory=random.Random)
    _pacers: dict[str, Pacer] = field(default_factory=dict)
    # Learned from every reply, per conversation: some are full of code, others mostly prose.
    _tokens_per_byte: dict[tuple[str, str], float] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def pacer(self, spec: ModelSpec) -> Pacer:
        with self._lock:
            if spec.id not in self._pacers:
                # If the requests of a day are few, none of them is risked to find out how the service counts.
                risk = spec.rpd is None
                self._pacers[spec.id] = Pacer(spec.default_rpm, spec.tpm if risk else int(spec.tpm * 0.95),
                                              trials=risk, clock=self.clock, sleep=self._wait)
            return self._pacers[spec.id]

    def _wait(self, seconds: float) -> None:
        """Sleep in the line for a slot, and leave it if the operator or the guard has said stop in the meantime."""
        self.sleep(seconds)
        if self.stop.is_set():
            raise Interrupted("stop requested")

    def list_models(self) -> list[dict[str, Any]]:
        """The Models endpoint. It lists metadata and generates nothing."""
        key = self.guard.key()
        models: list[dict[str, Any]] = []
        token = ""
        while True:
            url = f"{BASE_URL}/models?pageSize=200" + (f"&pageToken={token}" if token else "")
            status, text = self.transport(url, None, key, 60)
            if status != 200:
                raise BadRequest(status, redact(text)[:500])
            page = json.loads(text)
            models.extend(page.get("models", []))
            token = page.get("nextPageToken", "")
            if not token:
                return models

    def _size(self, spec: ModelSpec, conversation: str, payload: bytes) -> int:
        """About how many input tokens this is. Refuses what the free tier can never accept."""
        ratio = self._tokens_per_byte.get((spec.id, conversation)) or self._tokens_per_byte.get((spec.id, ""), 0.25)
        estimate = int(len(payload) * ratio)
        # The estimate is rough, and episodes of the same family begin alike. In doubt, the server decides.
        if estimate > spec.tpm * 1.4:
            raise PromptTooLarge(f"about {estimate} input tokens, but only {spec.tpm} a minute are free")
        return estimate

    def generate(self, model_id: str, body: dict[str, Any], *, purpose: str,
                 budget: AttemptBudget, run_key: str | None = None,
                 max_transient_retries: int | None = None) -> Reply:
        """One model turn. Waits out per-minute limits; raises at once on a daily limit.

        Overload replies (503) use up the daily quota like successes, so a model with a small
        one is not asked again right away. The caller rests and comes back later.
        """
        if max_transient_retries is None:
            max_transient_retries = 0 if require_allowed(model_id).scarce else self.max_transient_retries
        retries = max_transient_retries
        # "replace", because the name of a file can contain half a character.
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8", "replace")
        # All turns of an episode begin with the same message, so a new turn can use what the last one learned.
        conversation = hashlib.sha256(json.dumps(body["contents"][0]).encode()).hexdigest()
        attempt = silent = refused = too_large = 0
        slot: Slot | None = None
        while True:
            spec = self.guard.check_request(model_id, body)
            budget.require_room()
            pacer = self.pacer(spec)
            slot = pacer.wait(self._size(spec, conversation, payload), again=slot)
            if self.stop.is_set():
                raise Interrupted("stop requested")
            key = self.guard.key()
            started = self.clock()
            status, text = self.transport(f"{BASE_URL}/models/{spec.id}:generateContent",
                                          payload, key, spec.patience)
            latency = int((self.clock() - started) * 1000)
            if status == 200 and (data := _parsed(text)) is not None:
                reply = self._accept(spec, data, latency, purpose, run_key, budget)
                pacer.let_in(slot, reply.usage["prompt"])
                if reply.usage["prompt"]:
                    ratio = reply.usage["prompt"] / len(payload)
                    self._tokens_per_byte |= {(spec.id, conversation): ratio, (spec.id, ""): ratio}
                return reply
            verdict = self._reject(spec, status, text, latency, purpose, run_key)
            if verdict is not None and verdict.by_tokens:
                # Nobody else used up this minute, and still it is too much: the prompt alone is over the limit.
                too_large += pacer.refused(slot)
                if too_large == 2:
                    raise PromptTooLarge(f"refused twice, because only {spec.tpm} input tokens a minute are free")
                refused += 1
                if retries and refused <= MAX_REFUSALS:
                    continue  # It costs nothing, and the pacer knows when to ask again.
            elif status == 0:
                slot.done = True  # Nobody knows whether it was let in.
            else:
                pacer.let_in(slot)
            silent += status == 0 and latency >= 900 * spec.patience
            if silent == 2:
                raise ServiceUnavailable(f"{model_id}: no answer within {spec.patience:.0f} seconds, twice")
            if attempt == retries:
                raise ServiceUnavailable(f"{model_id}: failed {retries + 1} times (last status {status})")
            self.sleep(backoff_delay(attempt, server_hint=verdict and verdict.retry_after, rng=self.rng))
            attempt += 1

    def _record(self, spec: ModelSpec, status: int, outcome: str, latency: int, purpose: str,
                run_key: str | None, **extra: Any) -> None:
        now = utc_now()
        self.ledger.record(CallRecord(at=iso(now), quota_day=quota_day(now), model=spec.id, purpose=purpose,
                                      run_key=run_key, http_status=status, outcome=outcome,
                                      latency_ms=latency, **extra))

    def _accept(self, spec: ModelSpec, data: dict[str, Any], latency: int, purpose: str,
                run_key: str | None, budget: AttemptBudget) -> Reply:
        usage = data.get("usageMetadata", {})
        prompt = int(usage.get("promptTokenCount", 0))
        cached = int(usage.get("cachedContentTokenCount", 0))
        thoughts = int(usage.get("thoughtsTokenCount", 0))
        output = int(usage.get("candidatesTokenCount", 0)) + thoughts
        version = str(data.get("modelVersion", ""))
        budget.requests += 1
        budget.total_tokens += prompt + output
        self._record(spec, 200, "ok", latency, purpose, run_key, model_version=version,
                     response_id=data.get("responseId"), prompt_tokens=prompt, cached_tokens=cached,
                     output_tokens=output, thought_tokens=thoughts,
                     list_price_usd=list_price_usd(spec, prompt, cached, output))
        if not served_as_requested(spec.id, version):  # Also if the answer does not say who has written it.
            self.guard.halt(f"{spec.id} was served as {version or 'an unnamed model'}")
            raise UnexpectedModelServed(f"asked for {spec.id}, served by {version or 'an unnamed model'}")
        candidates = data.get("candidates") or [{}]
        content = candidates[0].get("content") or {}
        content.setdefault("role", "model")
        content.setdefault("parts", [])
        blocked = data.get("promptFeedback", {}).get("blockReason", "NONE")
        reason = candidates[0].get("finishReason") or blocked
        return Reply(content, str(reason), version,
                     {"prompt": prompt, "cached": cached, "output": output, "thoughts": thoughts}, latency)

    def _reject(self, spec: ModelSpec, status: int, text: str, latency: int, purpose: str,
                run_key: str | None) -> QuotaVerdict | None:
        """Record a failed call. Returns if a retry makes sense, otherwise raises."""
        if status == 429:
            verdict = parse_429(text)
            self._record(spec, status, verdict.kind.value, latency, purpose, run_key,
                         quota_ids=",".join(verdict.quota_ids) or None, quota_limit=verdict.limit)
            if verdict.kind is QuotaKind.NOT_FREE_TIER:
                self.guard.halt(f"{spec.id} returned a quota that is not free tier: {verdict.quota_ids}")
                raise PaidTierSuspected(f"quota ids {verdict.quota_ids} are not labelled free tier")
            if verdict.kind is QuotaKind.PER_DAY:
                raise DailyQuotaExhausted(spec.id, verdict)
            if verdict.kind is QuotaKind.NO_FREE_QUOTA:
                raise NoFreeQuota(spec.id, verdict)
            if verdict.kind is QuotaKind.PER_MINUTE:
                self.pacer(spec).learn(**{"tpm_limit" if verdict.by_tokens else "rpm_limit": verdict.limit})
            return verdict
        transient = status in (0, 200, 408) or status >= 500  # 200 if the reply arrived damaged.
        self._record(spec, status, "transient" if transient else "rejected", latency, purpose, run_key)
        if transient:
            return None
        if 300 <= status < 400 or status in (401, 403, 404) or (status == 400 and _ABOUT_ACCESS.search(text)):
            raise AccessRefused(f"HTTP {status}: {redact(text)[:300]}")
        raise BadRequest(status, redact(text)[:800])


def allowed_and_listed(listed: list[dict[str, Any]]) -> list[str]:
    """Allowlisted ids that the key can see and that support generateContent."""
    usable = []
    for model in listed:
        model_id = str(model.get("name", "")).removeprefix("models/")
        try:
            require_allowed(model_id)
        except PermissionError:
            continue
        if "generateContent" in model.get("supportedGenerationMethods", []):
            usable.append(model_id)
    return sorted(usable)
