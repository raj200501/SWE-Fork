"""The $0 guarantee, tested against a fake server. No test here touches the network."""
from __future__ import annotations

import json
import pickle
import sqlite3
import threading
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from swefork.llm.costs import CostLedger
from swefork.llm.errors import (
    AccessRefused,
    AttemptCapReached,
    BadRequest,
    DailyQuotaExhausted,
    GuardViolation,
    Interrupted,
    NoFreeQuota,
    PaidTierSuspected,
    PromptTooLarge,
    QuotaKind,
    ServiceUnavailable,
    UnexpectedModelServed,
    parse_429,
)
from swefork.llm.gemini import AttemptBudget, GeminiClient, allowed_and_listed, http_transport
from swefork.llm.guard import ApiKey, FreeTierGuard
from swefork.llm.models import (
    ALLOWLIST,
    ModelNotAllowed,
    list_price_usd,
    require_allowed,
    served_as_requested,
)
from swefork.llm.pacing import Pacer, backoff_delay
from swefork.util.clock import next_quota_reset, quota_day
from swefork.util.redact import redact

MODEL = "gemini-3.1-flash-lite"
FAKE_KEY = "A" + "Q." + "unit-test-value-" * 3
BODY = {"contents": [{"role": "user", "parts": [{"text": "hi"}]}],
        "generationConfig": {"maxOutputTokens": 64}}


def quota_body(quota_id: str, value: str = "20", delay: str | None = None) -> str:
    details = [{"@type": "type.googleapis.com/google.rpc.QuotaFailure",
                "violations": [{"quotaMetric": "m", "quotaId": quota_id, "quotaValue": value}]}]
    if delay:
        details.append({"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay})
    return json.dumps({"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED",
                                 "details": details}})


PER_DAY = quota_body("GenerateRequestsPerDayPerProjectPerModel-FreeTier", "20", "31s")
PER_MINUTE = quota_body("GenerateRequestsPerMinutePerProjectPerModel-FreeTier", "10", "7s")
PAID = quota_body("GenerateRequestsPerMinutePerProjectPerModel-PaidTier", "1000")


def ok(version: str = MODEL, text: str = "hello", prompt: int = 1000) -> str:
    return json.dumps({
        "candidates": [{"content": {"role": "model", "parts": [{"text": text, "thoughtSignature": "sig=="}]},
                        "finishReason": "STOP"}],
        "usageMetadata": {"promptTokenCount": prompt, "cachedContentTokenCount": 400,
                          "candidatesTokenCount": 50, "thoughtsTokenCount": 150},
        "modelVersion": version, "responseId": "r1"})


class FakeServer:
    """Scripted replies plus a clock that only moves when the client sleeps."""

    def __init__(self, *replies: tuple[int, str]) -> None:
        self.replies, self.urls, self.slept, self.now = list(replies), [], [], 0.0
        self.timeouts: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds

    def __call__(self, url, body, key, timeout):
        assert isinstance(key, ApiKey)
        self.urls.append(url)
        self.timeouts.append(timeout)
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


@pytest.fixture(autouse=True)
def confirmed(monkeypatch):
    monkeypatch.setenv("SWE_FORK_CONFIRM_FREE_TIER_PROJECT", "1")
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)


def make(server: FakeServer, tmp_path) -> GeminiClient:
    return GeminiClient(FreeTierGuard(tmp_path / "HALT.json"), CostLedger(":memory:"),
                        transport=server, sleep=server.sleep, clock=lambda: server.now)


def call(client: GeminiClient, model: str = MODEL, body=BODY, budget=None, **kw):
    return client.generate(model, body, purpose="test", budget=budget or AttemptBudget(50, 10**6), **kw)


@pytest.mark.parametrize("value", [None, "", "0", "true", "yes"])
def test_no_request_leaves_without_operator_confirmation(monkeypatch, tmp_path, value):
    if value is None:
        monkeypatch.delenv("SWE_FORK_CONFIRM_FREE_TIER_PROJECT")
    else:
        monkeypatch.setenv("SWE_FORK_CONFIRM_FREE_TIER_PROJECT", value)
    server = FakeServer((200, ok()))
    client = make(server, tmp_path)
    for action in (lambda: call(client), client.list_models):
        with pytest.raises(GuardViolation):
            action()
    assert server.urls == []


@pytest.mark.parametrize("model", [
    "gemini-4-carbon", "gemini-4-neon", "gemini-4-argon", "gemini-3.1-pro-preview", "gemini-2.5-pro",
    "gemini-3.7-flash", "gemini-3.5-flash", "gemini-flash-latest", "gemini-3.8-flash-tts",
    "gemini-3.1-flash-image", "models/gemini-3.8-flash", "gemini-3.8-flash ", "GEMINI-3.8-FLASH", ""])
def test_paid_rerouted_and_unknown_models_never_reach_the_server(tmp_path, model):
    server = FakeServer((200, ok()))
    with pytest.raises(ModelNotAllowed):
        call(make(server, tmp_path), model)
    assert server.urls == []


def test_hard_block_wins_even_if_a_paid_model_is_added_to_the_allowlist(monkeypatch):
    monkeypatch.setitem(ALLOWLIST, "gemini-4-carbon", ALLOWLIST[MODEL])
    with pytest.raises(ModelNotAllowed, match="hard-blocked"):
        require_allowed("gemini-4-carbon")


@pytest.mark.parametrize("extra", [
    {"cachedContent": "cachedContents/x"}, {"serviceTier": "priority"}, {"tools": [{"googleSearch": {}}]},
    {"tools": [{"functionDeclarations": [], "codeExecution": {}}]},
    {"generationConfig": {"maxOutputTokens": 64, "responseModalities": ["IMAGE"]}},
    {"generationConfig": {}}, {"generationConfig": {"maxOutputTokens": 10**6}}])
def test_paid_add_ons_and_unbounded_output_are_refused(tmp_path, extra):
    server = FakeServer((200, ok()))
    with pytest.raises(GuardViolation):
        call(make(server, tmp_path), body=BODY | extra)
    assert server.urls == []


def test_quota_not_labelled_free_tier_halts_every_model_in_every_process(tmp_path):
    server = FakeServer((429, PAID))
    client = make(server, tmp_path)
    with pytest.raises(PaidTierSuspected):
        call(client)
    assert len(server.urls) == 1
    other_process = make(FakeServer((200, ok("gemini-3.6-flash"))), tmp_path)
    with pytest.raises(GuardViolation, match="halted"):
        call(other_process, "gemini-3.6-flash")
    assert other_process.transport.urls == []


def test_silent_reroute_to_another_model_halts_collection(tmp_path):
    client = make(FakeServer((200, ok("gemini-4-carbon"))), tmp_path)
    with pytest.raises(UnexpectedModelServed):
        call(client)
    with pytest.raises(GuardViolation, match="halted"):
        call(client)


def test_daily_quota_is_never_retried(tmp_path):
    server = FakeServer((429, PER_DAY))
    client = make(server, tmp_path)
    with pytest.raises(DailyQuotaExhausted) as caught:
        call(client)
    assert len(server.urls) == 1
    assert caught.value.verdict.limit == 20
    assert client.ledger.observed_daily_limit(MODEL) == 20


def test_zero_limit_means_the_model_is_not_offered(tmp_path):
    server = FakeServer((429, quota_body("GenerateRequestsPerDayPerProjectPerModel-FreeTier", "0")))
    with pytest.raises(NoFreeQuota):
        call(make(server, tmp_path))
    assert len(server.urls) == 1


def test_minute_quota_waits_for_the_server_hint_then_slows_down(tmp_path):
    server = FakeServer((429, PER_MINUTE), (200, ok()))
    client = make(server, tmp_path)
    before = client.pacer(ALLOWLIST["gemini-3.5-flash-lite"]).rpm
    assert call(client).text == "hello"
    assert max(server.slept) >= 7.0
    assert client.pacer(ALLOWLIST[MODEL]).rpm <= 8.5
    assert client.pacer(ALLOWLIST["gemini-3.5-flash-lite"]).rpm == before


def test_transient_errors_are_retried_then_reported_as_infrastructure(tmp_path):
    server = FakeServer((503, "overloaded"), (0, "ConnectionError"), (200, ok()))
    assert call(make(server, tmp_path)).text == "hello"
    down = FakeServer((503, "overloaded"))
    with pytest.raises(ServiceUnavailable):
        call(make(down, tmp_path), max_transient_retries=2)
    assert len(down.urls) == 3


def test_a_silent_connection_is_given_up_after_the_patience_for_this_model(tmp_path):
    for model in ("gemma-4-26b-a4b-it", "gemma-4-31b-it"):
        server = FakeServer((200, ok(model)))
        call(make(server, tmp_path), model)
        assert server.timeouts == [ALLOWLIST[model].patience]
    assert ALLOWLIST["gemma-4-26b-a4b-it"].patience < ALLOWLIST["gemma-4-31b-it"].patience


def test_silence_is_waited_out_twice_and_not_seven_times(tmp_path):
    server = FakeServer((0, "TimeoutError"))
    client = make(server, tmp_path)

    def silent(url, body, key, timeout):
        server.now += timeout
        return server(url, body, key, timeout)

    client.transport = silent
    with pytest.raises(ServiceUnavailable, match="no answer within 300 seconds, twice"):
        call(client, "gemma-4-31b-it")
    assert len(server.urls) == 2


def test_an_answer_that_arrives_damaged_is_asked_for_again(tmp_path):
    for damaged in ('{"candidates": [{"content": {"ro', "[]", ""):
        server = FakeServer((200, damaged), (200, ok()))
        client = make(server, tmp_path)
        assert call(client).text == "hello"
        assert [row["outcome"] for row in client.ledger.rows()][-2:] == ["transient", "ok"]


def test_an_answer_that_breaks_off_counts_as_a_lost_connection(monkeypatch):
    class Cut(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self):
            self.send_response(int(self.path[1:]))
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self.wfile.write(b"20\r\n{")  # Announces 32 bytes, sends one and hangs up.
            self.close_connection = True

        def log_message(self, *args):
            pass

    monkeypatch.setenv("no_proxy", "*")
    with HTTPServer(("127.0.0.1", 0), Cut) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        for status in (200, 503):
            seen, text = http_transport(f"http://127.0.0.1:{server.server_port}/{status}", b"{}", ApiKey("x"), 5)
            assert seen == 0 and text.startswith("IncompleteRead")
        server.shutdown()


def test_a_redirect_never_takes_the_key_to_another_address(monkeypatch):
    asked = []

    class Elsewhere(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            self.send_response(int(self.path[1:]))
            self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/200")
            self.send_header("Content-Length", "0")
            self.end_headers()
        do_POST = do_GET

        def log_message(self, *args):
            pass

    monkeypatch.setenv("no_proxy", "*")
    with HTTPServer(("127.0.0.1", 0), Elsewhere) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        start = f"http://127.0.0.1:{server.server_port}"
        for status in (301, 302, 303, 307, 308):
            for body in (None, b"{}"):
                assert http_transport(f"{start}/{status}", body, ApiKey("x"), 5)[0] == status
        server.shutdown()
    assert "/200" not in asked and len(asked) == 10


@pytest.mark.parametrize(("status", "text"), [
    (302, ""), (401, "no"), (403, "The caller does not have permission"), (404, "model not found"),
    (400, "API key not valid. Please pass a valid API key."), (400, "User location is not supported for the API use.")])
def test_refused_access_waits_like_an_outage_and_is_not_asked_again_at_once(tmp_path, status, text):
    server = FakeServer((status, text))
    with pytest.raises(AccessRefused) as caught:
        call(make(server, tmp_path))
    assert isinstance(caught.value, ServiceUnavailable) and len(server.urls) == 1


def test_models_with_a_tiny_daily_quota_are_never_retried_at_once(tmp_path):
    """A 503 uses up the daily quota like a success, so quick retries would waste most of it."""
    assert {spec.id for spec in ALLOWLIST.values() if spec.scarce} == {
        "gemini-helium", "gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3-flash-preview"}
    server = FakeServer((503, "overloaded"), (200, ok()))
    with pytest.raises(ServiceUnavailable):
        call(make(server, tmp_path), "gemini-3.8-flash")
    assert len(server.urls) == 1


def test_a_stop_request_also_ends_the_retries(tmp_path):
    server = FakeServer((503, "overloaded"), (200, ok()))
    client = make(server, tmp_path)

    def stop_while_waiting(seconds: float) -> None:
        server.sleep(seconds)
        client.stop.set()

    client.sleep = stop_while_waiting
    with pytest.raises(Interrupted):
        call(client)
    assert len(server.urls) == 1


def test_bad_request_is_not_retried_and_does_not_leak_the_key(tmp_path):
    server = FakeServer((400, f"invalid {FAKE_KEY}"))
    with pytest.raises(BadRequest) as caught:
        call(make(server, tmp_path))
    assert len(server.urls) == 1 and FAKE_KEY not in str(caught.value)


def test_attempt_caps_stop_a_runaway_loop(tmp_path):
    client = make(FakeServer((200, ok())), tmp_path)
    budget = AttemptBudget(max_requests=3, max_total_tokens=10**6)
    for _ in range(3):
        call(client, budget=budget)
    with pytest.raises(AttemptCapReached):
        call(client, budget=budget)
    small = AttemptBudget(max_requests=99, max_total_tokens=1500)
    call(client, budget=small)
    call(client, budget=small)
    with pytest.raises(AttemptCapReached):
        call(client, budget=small)


def test_ledger_simulates_list_price_bills_zero_and_cannot_be_rewritten(tmp_path):
    client = make(FakeServer((200, ok())), tmp_path)
    call(client)
    (row,) = client.ledger.totals()
    assert row["list_price_usd"] == pytest.approx((600 * 0.25 + 400 * 0.025 + 200 * 1.50) / 1e6, abs=1e-6)
    assert row["billed_usd"] == 0
    for statement in ("UPDATE api_calls SET list_price_usd = 0", "DELETE FROM api_calls"):
        with pytest.raises(sqlite3.Error, match="append-only"):
            client.ledger._db.execute(statement)


def test_the_summary_of_all_calls_shows_limits_and_whether_they_are_free(tmp_path):
    gemma = "gemma-4-31b-it"
    refusal = quota_body("GenerateContentInputTokensPerModelPerMinute-FreeTier", "16000", "1s")
    client = make(FakeServer((429, refusal), (200, ok(gemma)), (200, ok())), tmp_path)
    call(client, gemma)
    call(client)
    summary = client.ledger.summary()
    assert summary["total"]["requests"] == 3 and summary["total"]["billed_usd"] == 0
    assert summary["limits_quoted_by_the_service"] == {gemma: {"input_tokens_a_minute": 16000}}
    assert summary["quota_messages_that_name_the_free_tier"] == {"hits": 1, "n": 1}


def test_model_turn_is_returned_unchanged_so_signatures_survive(tmp_path):
    reply = call(make(FakeServer((200, ok())), tmp_path))
    assert reply.content == {"role": "model", "parts": [{"text": "hello", "thoughtSignature": "sig=="}]}


def test_key_is_sent_only_in_the_header_and_never_shown(tmp_path):
    server = FakeServer((200, ok()))
    client = make(server, tmp_path)
    call(client)
    assert all(FAKE_KEY not in url for url in server.urls)
    key = client.guard.key()
    assert FAKE_KEY not in f"{key} {key!r} {key:>5}"
    with pytest.raises(TypeError):
        pickle.dumps(key)
    assert FAKE_KEY not in redact(f"trace {FAKE_KEY} end")


@pytest.mark.parametrize(("raw", "kind"), [
    (PER_DAY, QuotaKind.PER_DAY), (PER_MINUTE, QuotaKind.PER_MINUTE), (PAID, QuotaKind.NOT_FREE_TIER),
    ("[" + PER_DAY + "]", QuotaKind.PER_DAY), ("not json", QuotaKind.UNLABELLED),
    ("[]", QuotaKind.UNLABELLED),
    ('{"error": {"message": "Resource exhausted"}}', QuotaKind.UNLABELLED),
    ('{"error": {"message": "limit: 0, model: x"}}', QuotaKind.NO_FREE_QUOTA),
    ('{"error": {"message": "metric: x.com/generate_content_free_tier_requests, limit: 20"}}', QuotaKind.UNLABELLED),
    ('{"error": {"message": "metric: x.com/generate_content_paid_tier_requests, limit: 20"}}',
     QuotaKind.NOT_FREE_TIER),
    (quota_body("GenerateContentInputTokensPerModelPerMinute-FreeTier", "250000"), QuotaKind.PER_MINUTE)])
def test_quota_classification(raw, kind):
    assert parse_429(raw).kind is kind


@pytest.mark.parametrize(("version", "expected"), [
    (MODEL, True), (f"models/{MODEL}", True), (f"{MODEL}-001", True), (f"{MODEL}-05-2026", True),
    (f"{MODEL}-preview-05-2026", True), (f"{MODEL}-image", False), ("gemini-3.1-flash", False),
    ("gemini-4-carbon", False), ("", False)])
def test_served_model_check(version, expected):
    assert served_as_requested(MODEL, version) is expected


def test_quota_day_follows_pacific_midnight_in_winter_and_summer():
    assert quota_day(datetime(2027, 1, 1, 7, 59, tzinfo=UTC)) == "2026-12-31"
    assert quota_day(datetime(2027, 1, 1, 8, 0, tzinfo=UTC)) == "2027-01-01"
    assert next_quota_reset(datetime(2027, 1, 1, 8, 0, tzinfo=UTC)) == datetime(2027, 1, 2, 8, tzinfo=UTC)
    assert next_quota_reset(datetime(2027, 7, 1, 12, tzinfo=UTC)) == datetime(2027, 7, 2, 7, tzinfo=UTC)


def test_pacer_spaces_requests_and_respects_the_token_window():
    now = [0.0]
    pacer = Pacer(6, tpm=1000, trials=False, clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))
    starts = []
    for _ in range(4):
        pacer.wait(400)
        starts.append(now[0])
    assert starts[:2] == [0.0, 10.0]
    assert starts[2] >= 60.0  # A third 400-token request would exceed 1000 tokens in the window.


def test_client_learns_token_sizes_and_never_sends_what_cannot_fit(tmp_path):
    gemma = "gemma-4-31b-it"
    server = FakeServer((200, ok(gemma, prompt=15_000)))
    client = make(server, tmp_path)
    body = {"contents": [{"role": "user", "parts": [{"text": "x" * 30_000}]}],
            "generationConfig": {"maxOutputTokens": 64}}
    call(client, gemma, body)  # The first guess is about 7,500 tokens.
    body["contents"].append({"role": "user", "parts": [{"text": "x" * 15_000}]})  # Now about 22,500 tokens.
    with pytest.raises(PromptTooLarge):
        call(client, gemma, body)
    assert len(server.urls) == 1


def test_token_sizes_are_learned_per_conversation(tmp_path):
    """Code has more tokens per byte than prose. One must not decide about the other."""
    gemma, limit = "gemma-4-31b-it", ALLOWLIST["gemma-4-31b-it"].tpm
    server = FakeServer((200, ok(gemma, prompt=12_000)), (200, ok(gemma, prompt=8_000)))
    client = make(server, tmp_path)

    def talk(opening: str, size: int) -> dict:
        return {"contents": [{"role": "user", "parts": [{"text": opening}]},
                             {"role": "user", "parts": [{"text": "x" * size}]}],
                "generationConfig": {"maxOutputTokens": 64}}

    call(client, gemma, talk("dense", 40_000))  # 0.3 tokens per byte.
    call(client, gemma, talk("light", 40_000))  # 0.2 tokens per byte.
    with pytest.raises(PromptTooLarge):
        call(client, gemma, talk("dense", 80_000))
    call(client, gemma, talk("light", 80_000))
    call(client, gemma, talk("never seen", int(limit / 0.2 * 1.2)))  # Only a guess, so the server may decide.
    assert len(server.urls) == 4


def test_a_prompt_that_is_refused_although_nobody_else_asked_is_too_large(tmp_path):
    gemma = "gemma-4-31b-it"
    refusal = quota_body("GenerateContentInputTokensPerModelPerMinute-FreeTier", "16000", "20s")
    server = FakeServer((429, refusal))
    with pytest.raises(PromptTooLarge, match="refused twice"):
        call(make(server, tmp_path), gemma, {"contents": [{"role": "user", "parts": [{"text": "x" * 62_000}]}],
                                             "generationConfig": {"maxOutputTokens": 64}})
    assert len(server.urls) == 2 and sum(server.slept) >= 60


def test_a_large_prompt_is_not_overtaken_forever():
    """Small prompts always fit into the rest of the minute. A large one has to get its turn as well."""
    now, lock = [0.0], threading.Lock()

    def sleep(seconds: float) -> None:
        time.sleep(0.001)
        with lock:
            now[0] += seconds

    pacer = Pacer(600, tpm=1000, clock=lambda: now[0], sleep=sleep)
    order: list[str] = []

    def ask(name: str, tokens: int, times: int) -> None:
        for _ in range(times):
            pacer.wait(tokens)
            order.append(name)

    small = [threading.Thread(target=ask, args=("small", 300, 15)) for _ in range(2)]
    for thread in small:
        thread.start()
    large = threading.Thread(target=ask, args=("large", 900, 1))
    large.start()
    for thread in (*small, large):
        thread.join(20)
    assert sorted(order) == ["large"] + ["small"] * 30


def test_backoff_never_undercuts_the_server_hint():
    assert all(backoff_delay(0, server_hint=30.0) > 30.0 for _ in range(50))
    assert all(backoff_delay(20) <= 120.0 for _ in range(50))


def test_models_list_is_filtered_to_the_allowlist():
    listed = [{"name": f"models/{m}", "supportedGenerationMethods": ["generateContent"]}
              for m in (MODEL, "gemini-4-carbon", "gemini-unknown")]
    listed.append({"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["countTokens"]})
    assert allowed_and_listed(listed) == [MODEL]


def test_list_price_is_zero_for_models_without_a_paid_price():
    assert list_price_usd(ALLOWLIST["gemma-4-31b-it"], 10**6, 0, 10**6) == 0.0
