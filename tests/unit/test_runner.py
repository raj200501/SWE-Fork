"""Collection survives quota stops, crashes and broken infrastructure without changing any result."""
from __future__ import annotations

import json
import threading
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from swefork.engine import PROTOCOL, Suspended, TurnLimits
from swefork.llm.costs import CallRecord, CostLedger
from swefork.llm.errors import UnexpectedModelServed
from swefork.llm.models import ALLOWLIST
from swefork.runner import collect
from swefork.runner.collect import Collector, quota_rest
from swefork.runner.matrix import Job, Matrix, MatrixError
from swefork.runner.queue import LeaseLost, Queue
from swefork.trajectory import NODES

MODEL = "gemini-3.1-flash-lite"
NIGHT = datetime(2027, 1, 2, 20, tzinfo=UTC)


def config(tmp_path, **changes):
    row = {"name": "test", "protocol": PROTOCOL, "seed": 7, "families": {"a": "da", "b": "db"},
           "models": [{"id": MODEL, "workers": 1}], "limits": vars(TurnLimits()), "stop_at": "2027-01-05T08:00:00Z",
           "stages": [{"name": "main", "reps": [1], "nodes": ["t1", "t2"]}]} | changes
    path = tmp_path / "matrix.json"
    path.write_text(json.dumps(row))
    return path


def jobs(count: int = 1) -> list[Job]:
    return [Job(MODEL, f"f{i}", 1, node, rank=10 * i + n) for i in range(count) for n, node in enumerate(("t1", "t2"))]


class Clock:
    def __init__(self, at: datetime = NIGHT) -> None:
        self.at = at

    def __call__(self) -> datetime:
        return self.at

    def seconds(self) -> float:
        return self.at.timestamp()


# The queue


def test_parallel_workers_never_get_the_same_job(tmp_path):
    Queue(tmp_path / "q.sqlite3").add(jobs(40))
    taken: list[str] = []

    def worker(index: int) -> None:
        queue = Queue(tmp_path / "q.sqlite3")  # Own connection, as in a second process.
        while (claim := queue.claim(MODEL, f"w{index}", 60)) is not None:
            taken.append(claim.job.id)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(taken) == 40 and len(set(taken)) == 40


def test_children_wait_for_their_parent_and_start_from_its_state():
    queue = Queue(":memory:")
    queue.add(jobs())
    first = queue.claim(MODEL, "w", 60)
    assert first.job.node == "t1" and first.parent_state is None
    assert queue.claim(MODEL, "w2", 60) is None
    queue.finish(first, "state-1")
    second = queue.claim(MODEL, "w", 60)
    assert (second.job.node, second.parent_state) == ("t2", "state-1")


def test_a_dead_worker_loses_its_job_and_cannot_write_a_result_later():
    clock = Clock()
    queue = Queue(":memory:", clock.seconds)
    queue.add(jobs())
    lost = queue.claim(MODEL, "dead", 60)
    assert queue.claim(MODEL, "other", 60) is None
    clock.at += timedelta(seconds=61)
    assert queue.claim(MODEL, "other", 60).job == lost.job
    with pytest.raises(LeaseLost):
        queue.finish(lost, "late")


# The matrix


def test_collection_order_is_reproducible_and_keeps_siblings_together(tmp_path):
    nodes = ["t1", "t2", "t3", "t4.no_reminder", "t4.explicit_reminder", "t5.superseded"]
    path = config(tmp_path, families={name: name for name in "abcdefgh"},
                  models=[{"id": MODEL}, {"id": "gemma-4-31b-it"}],
                  stages=[{"name": "main", "reps": [1, 2], "nodes": nodes}])
    matrix = Matrix.load(path)
    order = matrix.jobs()
    assert order == Matrix.load(path).jobs() and len(order) == 2 * 2 * 8 * 6
    place = {job.id: i for i, job in enumerate(order)}
    assert all(place[job.parent] < place[job.id] for job in order if job.parent)
    mine = [job for job in order if job.model == MODEL]
    assert [j.rank for j in mine] == list(range(len(mine)))
    firsts = set()
    for start in range(0, len(mine), 6):
        group = mine[start:start + 6]
        assert len({(j.family, j.rep) for j in group}) == 1
        assert {group[3].node, group[4].node} == {"t4.no_reminder", "t4.explicit_reminder"}
        firsts.add(group[3].node)
    assert len(firsts) == 2, "which sibling runs first must vary"
    families = [[j.family for j in order if (j.model, j.rep, j.node) == (m, 1, "t1")] for m in matrix.models]
    assert families[0] == families[1] != sorted(families[0])


def test_a_matrix_must_be_complete_and_match_the_code(tmp_path):
    with pytest.raises(MatrixError, match="needs t2"):
        Matrix.load(config(tmp_path, stages=[{"name": "x", "reps": [1], "nodes": ["t1", "t3"]}]))
    with pytest.raises(MatrixError, match="protocol"):
        Matrix.load(config(tmp_path, protocol=PROTOCOL + 1))


# The collector, with a stand-in for the engine


class FakeEngine:
    """Replaces TurnEngine. ``script`` maps a job to what happens on each try."""

    script: dict[tuple[str, str], list[object]]
    seen: list[tuple[str, str, str | None]]
    players: dict[str, str]

    def __init__(self, family, agent, store, limits) -> None:
        self.family, self.agent = family, agent

    def run(self, node: str, state: str | None, key: str) -> dict:
        FakeEngine.seen.append((self.family.slug, node, state))
        FakeEngine.players[node] = self.agent.describe()["model"]
        plan = FakeEngine.script.get((self.family.slug, node), [])
        step = plan.pop(0) if plan else None
        if isinstance(step, Exception):
            raise step
        return {"run_key": key, "state": f"{self.family.slug}-{node}", "spent": {"requests": 3},
                "submissions": [{"how": "submitted", "hidden": {"violations": []}}]}


@pytest.fixture
def start(tmp_path, monkeypatch):
    monkeypatch.setattr(collect, "TurnEngine", FakeEngine)
    monkeypatch.setattr(collect.time, "sleep", lambda s: None)
    monkeypatch.setattr(collect, "reference_player",
                        lambda family: SimpleNamespace(describe=lambda: {"model": "reference"}))
    FakeEngine.script, FakeEngine.seen, FakeEngine.players = {}, [], {}
    clock = Clock()

    def make(database: str = "q.sqlite3", healthy=lambda: True, folder="live", **changes) -> Collector:
        matrix = Matrix.load(config(tmp_path, **changes))
        families = {slug: SimpleNamespace(slug=slug, digest=f"d{slug}") for slug in "ab"}
        collector = Collector(matrix, families, lambda model: SimpleNamespace(describe=lambda: {"model": model}),
                              tmp_path / folder, Queue(tmp_path / database, clock.seconds), CostLedger(":memory:"),
                              healthy=healthy, now=clock)
        # Waiting moves the clock instead of taking time.
        collector.stop.wait = lambda seconds=0: setattr(clock, "at", clock.at + timedelta(seconds=seconds)) or \
            collector.stop.is_set()
        collector._keep_leases = lambda: None
        return collector
    make.clock = clock
    return make


def events(collector: Collector) -> list[dict]:
    return [json.loads(line) for line in (collector.folder / "events.jsonl").read_text().splitlines()]


def test_a_quota_stop_keeps_progress_counts_no_failure_and_waits_for_the_reset(start):
    FakeEngine.script = {("a", "t1"): [Suspended("half-done", "quota", RuntimeError("daily"))]}
    collector = start()
    assert collector.run() is None
    assert ("a", "t1", "half-done") in FakeEngine.seen
    rows = {row["id"]: row for row in collector.queue.rows()}
    assert all(row["status"] == "done" and row["failures"] == 0 for row in rows.values())
    stop = next(e for e in events(collector) if e["kind"] == "suspended")
    rest = next(e for e in events(collector) if e["kind"] == "rest")
    assert stop["status"] == "quota" and rest["until"] == "2027-01-03T08:03:00Z"
    assert start.clock.at >= datetime(2027, 1, 3, 8, 3, tzinfo=UTC)
    assert not list((collector.folder / "suspended").rglob("*.json"))


@pytest.mark.parametrize(("model", "first"), [(MODEL, 5), ("gemini-3.8-flash", 15)])
def test_an_overloaded_service_gets_longer_and_longer_rests(start, model, first):
    def overload(progress: int) -> Suspended:
        return Suspended("half-done", "unavailable", RuntimeError("503"), progress)

    FakeEngine.script = {("a", "t1"): [overload(0), overload(0), overload(4), overload(0)]}
    collector = start(models=[{"id": model}], families={"a": "da"})
    assert collector.run() is None
    at = [datetime.fromisoformat(e["at"]) for e in events(collector) if e["kind"] == "rest"]
    until = [datetime.fromisoformat(e["until"]) for e in events(collector) if e["kind"] == "rest"]
    rests = [(b - a) / timedelta(minutes=1) for a, b in zip(at, until, strict=True)]
    assert rests == [first, 2 * first, first, 2 * first], "progress ends a row of overloads"


def test_a_script_can_play_the_past_and_the_model_takes_over_at_the_fork(start):
    nodes = ["t1", "t2", "t3", "t4.no_reminder", "t4.explicit_reminder", "t5.superseded"]
    stages = [{"name": "main", "reps": [1], "nodes": nodes}]
    own = start(stages=stages)
    assert own.run() is None and set(FakeEngine.players.values()) == {MODEL}
    handed = start("other.sqlite3", name="handed", stages=stages, models=[{"id": MODEL, "past": "reference"}],
                   folder="handed")
    assert handed.run() is None
    assert FakeEngine.players == dict.fromkeys(nodes[:3], "reference") | dict.fromkeys(nodes[3:], MODEL)
    with pytest.raises(MatrixError, match="past must be"):
        start(models=[{"id": MODEL, "past": "someone"}])


def test_the_queue_is_rebuilt_from_the_result_files(start):
    assert start().run() is None
    FakeEngine.seen = []
    again = start("empty.sqlite3")
    assert all(row["status"] == "done" for row in again.queue.rows())
    assert again.run() is None and FakeEngine.seen == []


def test_a_suspended_turn_continues_after_the_machine_was_lost(start):
    FakeEngine.script = {("a", "t1"): [Suspended("half-done", "stopped", RuntimeError())]}
    first = start()
    claim = first.queue.claim(MODEL, "w", 60)
    while claim.job.family != "a":
        claim = first.queue.claim(MODEL, "w", 60)
    first._run(claim)
    assert start("empty.sqlite3").run() is None
    assert FakeEngine.seen.count(("a", "t1", "half-done")) == 1


def test_results_of_another_matrix_are_refused(start):
    start().run()
    with pytest.raises(MatrixError, match="not produced by this matrix"):
        start("empty.sqlite3", name="other")


def test_changed_families_are_refused(start):
    with pytest.raises(MatrixError, match="has changed"):
        start(families={"a": "da", "b": "something else"})


def test_broken_infrastructure_is_retried_then_left_for_a_person(start):
    checks = iter([False, True])
    FakeEngine.script = {("a", "t1"): [OSError("docker is gone")] * 5}
    collector = start(healthy=lambda: next(checks, True))
    assert collector.run() is None
    rows = {row["id"]: row for row in collector.queue.rows()}
    dead = rows[f"{MODEL}/a.r1.t1"]
    assert dead["status"] == "dead" and "docker is gone" in dead["error"]
    assert rows[f"{MODEL}/a.r1.t2"]["status"] == "blocked"
    assert rows[f"{MODEL}/b.r1.t2"]["status"] == "done"
    assert not (collector.folder / "attempts" / MODEL / "a.r1.t1.json").exists(), "an error is not a result"


def test_repeated_trouble_opens_the_breaker_until_the_sandbox_works(start):
    FakeEngine.script = {(f, "t1"): [OSError("x")] * 2 for f in "ab"}
    checks = iter([False, False, True])
    collector = start(healthy=lambda: next(checks, True))
    collector.run()
    breaker = [e["state"] for e in events(collector) if e["kind"] == "breaker"]
    assert breaker == ["open", "open", "open", "closed"]
    assert all(row["status"] == "done" for row in collector.queue.rows())


def test_a_sign_of_billing_stops_everything(start):
    FakeEngine.script = {(f, "t1"): [UnexpectedModelServed("served by a paid model")] for f in "ab"}
    collector = start()
    assert "UnexpectedModelServed" in collector.run()
    assert len(FakeEngine.seen) == 1


def test_only_one_worker_goes_on_near_the_daily_limit(start):
    collector = start(models=[{"id": MODEL, "workers": 2}])
    call = CallRecord("2027-01-02T20:00:00Z", "2027-01-02", MODEL, "x", 200, "ok", 1)
    for _ in range(ALLOWLIST[MODEL].rpd - 41):
        collector.calls.record(call)
    assert collector._may_work(MODEL, 1)
    collector.calls.record(call)
    assert collector._may_work(MODEL, 0) and not collector._may_work(MODEL, 1)


def test_rest_after_a_daily_limit():
    reset = datetime(2027, 1, 3, 8, tzinfo=UTC)
    assert quota_rest(NIGHT) == reset + timedelta(minutes=3)
    late = reset + timedelta(minutes=10)
    assert quota_rest(late) == late + timedelta(hours=1), "a reset can arrive late, so ask again soon"


def test_every_turn_of_the_tree_can_be_a_job():
    for node in NODES:
        job = Job(MODEL, "a", 1, node)
        assert (job.parent is None) == (node == "t1")
