"""Minimal stateless client for models/{id}:generateContent, standard library only.

The stateless API is a deliberate choice. A checkpoint then contains the entire
conversation, including thought signatures, so a fork is an exact copy of local state
and never depends on anything kept on the server.
"""
from __future__ import annotations

import json
import random
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from swefork.llm.costs import CallRecord, CostLedger
from swefork.llm.errors import (
    AttemptCapReached,
    BadRequest,
    DailyQuotaExhausted,
    Interrupted,
    NoFreeQuota,
    PaidTierSuspected,
    PromptTooLarge,
    QuotaKind,
    ServiceUnavailable,
    UnexpectedModelServed,
    parse_429,
)
from swefork.llm.guard import ApiKey, FreeTierGuard
from swefork.llm.models import ModelSpec, list_price_usd, require_allowed, served_as_requested
from swefork.llm.pacing import Pacer, backoff_delay
from swefork.util.clock import iso, quota_day, utc_now
from swefork.util.redact import redact

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
MAX_RESPONSE_BYTES = 32 * 1024 * 1024

# (status, body text); status 0 means that the connection itself failed.
Transport = Callable[[str, bytes | None, ApiKey, float], tuple[int, str]]


def http_transport(url: str, body: bytes | None, key: ApiKey, timeout: float) -> tuple[int, str]:
    """Send one request. The key travels only in a header, never in the URL."""
    request = urllib.request.Request(url, data=body, method="POST" if body is not None else "GET")
    request.add_header("x-goog-api-key", key.reveal())
    if body is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read(MAX_RESPONSE_BYTES).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read(MAX_RESPONSE_BYTES).decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as error:
        return 0, f"{type(error).__name__}: {error}"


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
    _tokens_per_byte: dict[str, float] = field(default_factory=dict)  # Learned from every reply.
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def pacer(self, spec: ModelSpec) -> Pacer:
        with self._lock:
            if spec.id not in self._pacers:
                self._pacers[spec.id] = Pacer(spec.default_rpm, int(spec.tpm * 0.95), clock=self.clock,
                                              sleep=self.sleep)
            return self._pacers[spec.id]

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
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        for attempt in range(retries + 1):
            spec = self.guard.check_request(model_id, body)
            budget.require_room()
            estimate = int(len(payload) * self._tokens_per_byte.get(spec.id, 0.25))
            if estimate > spec.tpm * 0.97:
                raise PromptTooLarge(f"about {estimate} input tokens, but only {spec.tpm} a minute are free")
            self.pacer(spec).wait(estimate)
            # The operator or the guard may have said stop while this thread was waiting for its slot.
            if self.stop.is_set():
                raise Interrupted("stop requested")
            key = self.guard.key()
            started = time.monotonic()
            status, text = self.transport(f"{BASE_URL}/models/{spec.id}:generateContent",
                                          payload, key, spec.patience)
            latency = int((time.monotonic() - started) * 1000)
            if status == 200:
                reply = self._accept(spec, text, latency, purpose, run_key, budget)
                if reply.usage["prompt"]:
                    self._tokens_per_byte[spec.id] = reply.usage["prompt"] / len(payload)
                return reply
            hint = self._reject(spec, status, text, latency, purpose, run_key)
            if attempt < retries:
                self.sleep(backoff_delay(attempt, server_hint=hint, rng=self.rng))
        raise ServiceUnavailable(f"{model_id}: failed {retries + 1} times (last status {status})")

    def _record(self, spec: ModelSpec, status: int, outcome: str, latency: int, purpose: str,
                run_key: str | None, **extra: Any) -> None:
        now = utc_now()
        self.ledger.record(CallRecord(at=iso(now), quota_day=quota_day(now), model=spec.id, purpose=purpose,
                                      run_key=run_key, http_status=status, outcome=outcome,
                                      latency_ms=latency, **extra))

    def _accept(self, spec: ModelSpec, text: str, latency: int, purpose: str,
                run_key: str | None, budget: AttemptBudget) -> Reply:
        data = json.loads(text)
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
        if version and not served_as_requested(spec.id, version):
            self.guard.halt(f"{spec.id} was served as {version}")
            raise UnexpectedModelServed(f"asked for {spec.id}, served by {version}")
        candidates = data.get("candidates") or [{}]
        content = candidates[0].get("content") or {}
        content.setdefault("role", "model")
        content.setdefault("parts", [])
        blocked = data.get("promptFeedback", {}).get("blockReason", "NONE")
        reason = candidates[0].get("finishReason") or blocked
        return Reply(content, str(reason), version,
                     {"prompt": prompt, "cached": cached, "output": output, "thoughts": thoughts}, latency)

    def _reject(self, spec: ModelSpec, status: int, text: str, latency: int, purpose: str,
                run_key: str | None) -> float | None:
        """Record a failed call. Returns a wait hint if a retry makes sense, otherwise raises."""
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
                by_tokens = any("token" in q.lower() for q in verdict.quota_ids)
                self.pacer(spec).learn(**{"tpm_limit" if by_tokens else "rpm_limit": verdict.limit})
            return verdict.retry_after
        transient = status == 0 or status >= 500 or status == 408
        self._record(spec, status, "transient" if transient else "rejected", latency, purpose, run_key)
        if not transient:
            raise BadRequest(status, redact(text)[:800])
        return None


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
