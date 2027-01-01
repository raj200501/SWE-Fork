"""The pacer against models of the service, in a time that jumps to the next moment at which somebody wakes up."""
from __future__ import annotations

import heapq
import importlib.util
import itertools
import json
import math
import random
import threading
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_llm_safety import call, confirmed, ok, quota_body  # noqa: F401

from swefork.llm.costs import CostLedger
from swefork.llm.errors import Interrupted
from swefork.llm.gemini import GeminiClient
from swefork.llm.guard import FreeTierGuard
from swefork.llm.models import ALLOWLIST
from swefork.llm.pacing import Pacer, Slot, TokenMinute

MEASURED = Path(__file__).parents[2] / "results" / "probe" / "minute-quota.jsonl"
GEMMA = "gemma-4-31b-it"
LIMIT = ALLOWLIST[GEMMA].tpm


class VirtualTime:
    """Threads that only sleep and never compute for long. When all of them are asleep, the next one wakes up.

    Never two at once, not even at the same moment, so that the same happens in every run and on every machine.
    """

    def __init__(self) -> None:
        self.now, self.awake, self.count = 0.0, 0, 0
        self.sleepers: list[tuple[float, int]] = []
        self.changed = threading.Condition()

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        with self.changed:
            self.count += 1
            me = (self.now + seconds, self.count)
            heapq.heappush(self.sleepers, me)
            self._one_less_awake()
            self.changed.wait_for(lambda: me not in self.sleepers)

    def _one_less_awake(self) -> None:
        self.awake -= 1
        if not self.awake and self.sleepers:
            self.now = heapq.heappop(self.sleepers)[0]
            self.awake = 1
            self.changed.notify_all()

    def run(self, *jobs: Callable[[], None]) -> None:
        def work(job: Callable[[], None], begins: float) -> None:
            self.sleep(begins)
            try:
                job()
            finally:
                with self.changed:
                    self._one_less_awake()

        self.awake = len(jobs)
        threads = [threading.Thread(target=work, args=(job, i / 1000), daemon=True) for i, job in enumerate(jobs)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)
        assert not any(thread.is_alive() for thread in threads)


class Service:
    """Counts as the free tier did when we measured it, or the tokens of the last 60 seconds."""

    def __init__(self, time: VirtualTime, begins: float = 37.0, estimate: float = 0.8, sliding: bool = False) -> None:
        self.time, self.begins, self.estimate, self.sliding = time, begins, estimate, sliding
        self.counted: list[tuple[float, float]] = []
        self.let_in: list[tuple[float, int]] = []
        self.refused: list[float] = []

    def minute(self, at: float) -> int:
        return math.floor((at - self.begins) / 60)

    def admits(self, tokens: int) -> bool:
        now = self.time.now
        used = sum(size for at, size in self.counted
                   if (now - at < 60 if self.sliding else self.minute(at) == self.minute(now)))
        if used + self.estimate * tokens > LIMIT:
            self.refused.append(now)
            return False
        self.counted.append((now, self.estimate * tokens))
        self.let_in.append((now, tokens))
        return True

    def answers(self, tokens: int) -> None:
        self.counted.append((self.time.now, (1 - self.estimate) * tokens))

    def __call__(self, url: str, body: bytes, key: object, timeout: float) -> tuple[int, str]:
        """In place of the real service."""
        tokens = len(body) // 4
        if not self.admits(tokens):
            self.time.sleep(0.1)
            return 429, quota_body("GenerateContentInputTokensPerModelPerMinute-FreeTier", str(LIMIT), "37s")
        self.time.sleep(5)
        self.answers(tokens)
        return 200, ok(GEMMA, prompt=tokens)


def play(service: Service, sizes: list[Callable[[random.Random], int]], minutes: float, latency: float = 5.0) -> Pacer:
    """One thread for every entry of `sizes`. Each sends one request after the other, as the client does."""
    time, pacer = service.time, Pacer(8, LIMIT, clock=service.time.clock, sleep=service.time.sleep)

    def worker(index: int) -> None:
        rng = random.Random(index)
        while time.now < 60 * minutes:
            tokens, slot = sizes[index](rng), None
            while True:
                slot = pacer.wait(int(tokens * rng.uniform(0.97, 1.03)), again=slot)
                admitted = service.admits(tokens)
                time.sleep(latency if admitted else 0.1)
                if admitted:
                    break
                pacer.refused(slot)
            service.answers(tokens)
            pacer.let_in(slot, tokens)
            time.sleep(3)

    time.run(*(lambda index=index: worker(index) for index in range(len(sizes))))
    return pacer


def tokens_a_minute(service: Service) -> float:
    return sum(tokens for _, tokens in service.let_in) / (service.time.now / 60)


def test_we_understand_every_reply_of_the_measurement():
    rows = [json.loads(line) for line in MEASURED.read_text().splitlines()]
    found = {}
    for model in {row["model"] for row in rows}:
        minute = None
        for row in (row for row in rows if row["model"] == model):
            sent = datetime.fromisoformat(row["sent"]).timestamp()
            minute = minute or TokenMinute(LIMIT, sent)
            slot = Slot(row["about_tokens"], sent)
            minute.moment(1, sent)  # As if the next one asked for its moment.
            minute.send(slot, sent)
            if row["status"] == 429:
                minute.refused(slot, sent + row["seconds"])
            else:
                minute.let_in(slot, sent + row["seconds"], row.get("prompt_tokens"))
        assert minute._no_trials_until < sent, "no reply was a surprise"
        found[model] = minute.begins
    assert found["gemma-4-26b-a4b-it"] <= {55, 56, 57, 58, 59, 0} and 58 in found["gemma-4-26b-a4b-it"]
    assert found["gemma-4-31b-it"] <= {10, 11, 12, 13} and 11 in found["gemma-4-31b-it"]


def test_the_program_that_measured_it_still_writes_such_lines(tmp_path, monkeypatch, confirmed):  # noqa: F811
    spec = importlib.util.spec_from_file_location("measure", MEASURED.parents[2] / "scripts/measure_minute_quota.py")
    program = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(program)
    replies = [(200, ok(GEMMA, prompt=9_500)), (503, "overloaded"),
               (429, quota_body("GenerateContentInputTokensPerModelPerMinute-FreeTier", str(LIMIT), "46s"))]
    monkeypatch.setattr(program, "http_transport", lambda *_: replies.pop(0) if len(replies) > 1 else replies[0])
    seconds = itertools.count(1_800_000_000)  # One passes whenever the program looks at the clock.
    monkeypatch.setattr(program, "time", SimpleNamespace(time=lambda: next(seconds), sleep=lambda _: None))
    monkeypatch.setattr(program, "VAR", tmp_path)
    rows: list[dict] = []
    program.measure(GEMMA, 10_000, minutes=0.2, write=rows.append)
    stored = [json.loads(line) for line in MEASURED.read_text().splitlines()]
    assert [row["status"] for row in rows[:3]] == [200, 503, 429]
    for status, row in zip((200, 503, 429), rows, strict=False):
        assert list(row) == list(next(old for old in stored if old["status"] == status))
        assert len(row["sent"]) == len(stored[0]["sent"])


@pytest.mark.parametrize("begins", [0.3, 21.0, 37.5, 59.8])
def test_the_beginning_of_a_minute_is_found_after_few_refusals(begins):
    service = Service(VirtualTime(), begins)
    pacer = play(service, [lambda rng: 10_000], minutes=40)
    assert len(service.refused) <= 8
    assert len(pacer._minute.begins) <= 10
    assert any((second - begins) % 60 <= 1 or (begins - second) % 60 <= 1 for second in pacer._minute.begins)
    late = {service.minute(at) for at, _ in service.let_in if at > 900}
    assert len(late) >= 24, "then one of these requests goes in every minute"


def test_more_tokens_get_through_than_if_every_60_seconds_had_to_fit(monkeypatch):
    def size(rng: random.Random) -> int:
        return rng.choice([2_000, 4_000, 6_000, 8_000, 9_000, 10_000, 11_000])

    clever = Service(VirtualTime())
    play(clever, [size] * 3, minutes=240)
    monkeypatch.setattr(TokenMinute, "FEW", 60)  # So nothing is ever tried.
    careful = Service(VirtualTime())
    play(careful, [size] * 3, minutes=240)
    assert not careful.refused
    assert tokens_a_minute(clever) > 1.05 * tokens_a_minute(careful)
    assert len(clever.refused) < 10 * 4


def test_little_is_lost_if_a_service_counts_in_another_way(monkeypatch):
    def size(rng: random.Random) -> int:
        return rng.choice([4_000, 7_000, 9_000, 11_000])

    clever = Service(VirtualTime(), sliding=True)
    play(clever, [size] * 3, minutes=240)
    monkeypatch.setattr(TokenMinute, "FEW", 60)
    careful = Service(VirtualTime(), sliding=True)
    play(careful, [size] * 3, minutes=240)
    assert tokens_a_minute(clever) > 0.95 * tokens_a_minute(careful)
    assert len(clever.refused) < 30 * 4


def test_a_small_request_takes_what_is_left_of_a_minute_and_a_large_one_loses_nothing():
    now = [1000.0]
    pacer = Pacer(600, LIMIT, clock=lambda: now[0], sleep=lambda seconds: pytest.fail("nobody should have to wait"))
    minute = pacer._minute
    minute._begins = {38, 39}  # So the next minute begins at 1059 at the latest.
    pacer.let_in(pacer.wait(9_000), 9_000)
    now[0] += 5
    large, small = Slot(9_000, asked=now[0]), 5_000
    pacer._line.append(large)
    assert pacer._moment(large, now[0]) == pytest.approx(1059.05)
    assert pacer.wait(small).sent == 1005
    assert pacer._moment(large, now[0] + 1) == pytest.approx(1059.05)


def test_a_request_that_has_to_go_again_keeps_its_place():
    now = [0.0]
    pacer = Pacer(600, LIMIT, clock=lambda: now[0], sleep=lambda seconds: None)
    first = pacer.wait(100)
    now[0] = 5.0
    other = Slot(100, asked=3.0)
    pacer._line.append(other)
    assert pacer.wait(100, again=first).asked == 0.0
    assert pacer._line == [other]


def test_the_answer_to_an_older_request_counts_as_well():
    minute = TokenMinute(LIMIT, 0.0)
    early, large = Slot(10_000, 0.0), Slot(15_500, 0.0)
    minute.send(early, 0.0)
    minute.let_in(early, 55.0, 10_000)
    minute.send(large, 70.0)
    assert not minute.refused(large, 70.1), "so nobody can say that the large one is too large for any minute"


def test_after_a_surprise_nobody_goes_for_a_minute_and_nothing_is_tried_for_a_while():
    minute = TokenMinute(LIMIT, 0.0)
    minute._begins = {10, 11, 12}
    first, second = Slot(9_000, 0.0), Slot(9_000, 0.0)
    minute.send(first, 20.0)
    minute.let_in(first, 25.0, 9_000)
    minute.send(second, 75.0)  # A new minute has begun at 72 at the latest.
    assert not minute.refused(second, 75.1)
    assert len(minute.begins) == 60
    assert minute.moment(100, 76.0) == 135.0
    third = Slot(9_000, 0.0)
    minute.send(third, 135.0)
    assert minute.moment(9_000, 136.0) > 194, "sure of its place, because all before was sent a minute ago"


def prompt(tokens: int) -> dict:
    return {"contents": [{"role": "user", "parts": [{"text": "x" * (4 * tokens - 120)}]}],
            "generationConfig": {"maxOutputTokens": 64}}


def real_client(service: Service, tmp_path: Path) -> GeminiClient:
    return GeminiClient(FreeTierGuard(tmp_path / "HALT.json"), CostLedger(tmp_path / "calls.sqlite3"),
                        transport=service, sleep=service.time.sleep, clock=service.time.clock)


def test_a_refusal_for_tokens_costs_the_client_no_try_and_no_long_pause(tmp_path):
    service = Service(VirtualTime())
    client, replies = real_client(service, tmp_path), []

    def worker(tokens: int) -> None:
        while service.time.now < 3600:
            replies.append(call(client, GEMMA, prompt(tokens), max_transient_retries=1))

    service.time.run(*(lambda tokens=tokens: worker(tokens) for tokens in (10_000, 9_000, 4_000)))
    assert 3 < len(service.refused) < 20
    assert len(replies) == len(service.let_in)
    minutes = {service.minute(at) for at, tokens in service.let_in if tokens > 8_000 and at > 1200}
    assert len(minutes) >= 38, "a large prompt goes in nearly every minute"


def test_a_model_with_few_requests_a_day_never_risks_one(tmp_path):
    client = real_client(Service(VirtualTime()), tmp_path)
    for model, spec in ALLOWLIST.items():
        assert math.isinf(client.pacer(spec)._minute._no_trials_until) == (spec.rpd is not None), model


def test_a_stop_ends_the_waiting_for_a_slot_at_once(tmp_path):
    service = Service(VirtualTime())
    client, stopped = real_client(service, tmp_path), []

    def worker() -> None:
        with pytest.raises(Interrupted):
            while True:
                call(client, GEMMA, prompt(15_000))
        stopped.append(service.time.now)

    def operator() -> None:
        service.time.sleep(100)
        client.stop.set()

    service.time.run(worker, worker, operator)
    assert max(at for at, _ in service.let_in) <= 100
    assert len(stopped) == 2 and max(stopped) <= 100 + 5, "one may still have waited for its answer"
