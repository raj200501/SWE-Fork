"""Collection survives quota stops, crashes and broken infrastructure without changing any result."""
from __future__ import annotations

import itertools
import json
import sqlite3
import threading
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from swefork import cli
from swefork.engine import PROTOCOL, Suspended, TurnLimits
from swefork.llm.costs import CallRecord, CostLedger
from swefork.llm.errors import Interrupted, NoFreeQuota, UnexpectedModelServed
from swefork.llm.models import ALLOWLIST
from swefork.runner import collect
from swefork.runner.collect import LEASE, Collector, quota_rest
from swefork.runner.matrix import Job, Matrix, MatrixError
from swefork.runner.queue import Claim, LeaseLost, Queue
from swefork.trajectory import NODES
from swefork.util.clock import quota_day
from swefork.util.jsonio import write_json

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


def test_status_shows_how_far_a_collection_is(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "VAR", tmp_path)
    monkeypatch.setattr("swefork.util.clock.utc_now", lambda: NIGHT)
    path = config(tmp_path, families={name: name for name in "abcd"})
    queue = Queue(tmp_path / "test.sqlite3")
    queue.add(Matrix.load(path).jobs())
    done, lost, _ = (queue.claim(MODEL, "w", 60) for _ in range(3))
    queue.finish(done, "state")
    queue.fail(lost, "the disk was full", retry_after=0, max_failures=1)
    CostLedger(tmp_path / "calls.sqlite3").record(CallRecord("x", quota_day(NIGHT), MODEL, "x", 200, "ok", 1))
    assert cli.main(["status", str(path)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        f"{MODEL}: 1 requests today (limit not seen yet)",
        "    main           done 1  running 1  ready 2  blocked 3  dead 1",
        f"needs a look: {lost.job.id}: the disk was full"]
    queue.hold(MODEL, time.time() + 600, "daily quota used up")
    cli.main(["status", str(path)])
    assert "(limit not seen yet), resting: daily quota used up\n" in capsys.readouterr().out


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


def use_up(collector: Collector, requests: int) -> None:
    for _ in range(requests):
        collector.calls.record(CallRecord("2027-01-02T20:00:00Z", "2027-01-02", MODEL, "x", 200, "ok", 1))


def overload(progress: int = 0, reason: str = "unavailable") -> Suspended:
    return Suspended("half-done", reason, RuntimeError("503"), progress)


def events(collector: Collector) -> list[dict]:
    return [json.loads(line) for line in (collector.folder / "events.jsonl").read_text().splitlines()]


def test_a_quota_stop_keeps_progress_counts_no_failure_and_waits_for_the_reset(start):
    FakeEngine.script = {("a", "t1"): [Suspended("half-done", "quota", RuntimeError("daily"))]}
    collector = start()
    use_up(collector, 490)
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
    FakeEngine.script = {("a", "t1"): [overload(0), overload(0), overload(4), overload(0)]}
    collector = start(models=[{"id": model}], families={"a": "da"})
    assert collector.run() is None
    at = [datetime.fromisoformat(e["at"]) for e in events(collector) if e["kind"] == "rest"]
    until = [datetime.fromisoformat(e["until"]) for e in events(collector) if e["kind"] == "rest"]
    rests = [(b - a) / timedelta(minutes=1) for a, b in zip(at, until, strict=True)]
    assert rests == [first, 2 * first, first, 2 * first], "progress ends a row of overloads"


def test_a_turn_without_any_answer_lets_the_others_go_first(start):
    collector = start()
    first = collector.queue.rows()[0]["family"]
    other = {"a": "b", "b": "a"}[first]
    FakeEngine.script = {(first, "t1"): [overload() for _ in range(6)]}
    assert collector.run() is None
    assert [(family, node) for family, node, _ in FakeEngine.seen[:3]] == [(first, "t1"), (other, "t1"), (other, "t2")]
    waits = [datetime.fromisoformat(e["at"]) for e in events(collector) if e["kind"] == "suspended"]
    gaps = [(b - a) / timedelta(minutes=1) for a, b in itertools.pairwise(waits)]
    assert all(gap >= least for gap, least in zip(gaps, (10, 30, 90, 270, 360), strict=True))
    assert all(row["status"] == "done" for row in collector.queue.rows())


def test_no_rest_for_a_model_that_still_answers_others(start):
    collector = start()
    collector.calls.record(CallRecord("2027-01-02T19:59:00Z", "2027-01-02", MODEL, "x", 200, "ok", 1))
    FakeEngine.script = {(f, "t1"): [overload()] for f in "ab"}
    assert collector.run() is None
    assert not [e for e in events(collector) if e["kind"] == "rest"]


def test_a_turn_that_waits_in_vain_does_not_hold_up_the_others(start, monkeypatch):
    """Two requests without an answer take three minutes or more, and the model has answered just before them."""
    collector, play = start(), FakeEngine.run
    first = collector.queue.rows()[0]["family"]
    FakeEngine.script = {(first, "t1"): [overload() for _ in range(3)]}

    def run(self, node, state, key):
        silent = (self.family.slug, node) == (first, "t1") and FakeEngine.script[first, "t1"]
        start.clock.at += timedelta(minutes=4 if silent else 1)
        if not silent:
            at = collect.iso(start.clock.at)
            collector.calls.record(CallRecord(at, collect.quota_day(start.clock.at), MODEL, "x", 200, "ok", 1))
        return play(self, node, state, key)
    monkeypatch.setattr(FakeEngine, "run", run)
    collector.calls.record(CallRecord("2027-01-02T19:59:00Z", "2027-01-02", MODEL, "x", 200, "ok", 1))
    assert collector.run() is None
    rests = [e for e in events(collector) if e["kind"] == "rest"]
    tries = [e["at"] for e in events(collector) if e["kind"] == "suspended"]
    assert len(tries) == 3 and [(family, node) for family, node, _ in FakeEngine.seen[:3]] == [
        (first, "t1"), ({"a": "b", "b": "a"}[first], "t1"), ({"a": "b", "b": "a"}[first], "t2")]
    assert [e["at"] for e in rests] == tries[1:], "a rest only if nobody got an answer in the whole time of a try"


def test_refused_access_costs_no_turn(start):
    FakeEngine.script = {(f, "t1"): [overload(reason="refused") for _ in range(4)] for f in "ab"}
    collector = start()
    assert collector.run() is None
    assert all(row["status"] == "done" and row["failures"] == 0 for row in collector.queue.rows())
    assert {e["reason"] for e in events(collector) if e["kind"] == "rest"} == {"service refused"}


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


def test_a_new_start_gives_lost_turns_another_chance(start):
    FakeEngine.script = {("a", "t1"): [OSError("docker is gone")] * 3}
    collector = start()
    assert collector.run() is None and collector.queue.unfinished() == 2
    assert start().run() is None
    assert all(row["status"] == "done" for row in collector.queue.rows())


def test_a_result_the_queue_never_heard_of_is_not_played_again(start):
    collector = start()
    finish, broken = collector.queue.finish, [sqlite3.OperationalError("database is locked")]

    def sometimes(claim, state):
        if broken:
            raise broken.pop()
        finish(claim, state)

    collector.queue.finish = sometimes
    assert collector.run() is None
    assert len(FakeEngine.seen) == len(set(FakeEngine.seen)) == 4
    assert all(row["status"] == "done" for row in collector.queue.rows())


def test_a_model_without_free_quota_rests_and_loses_no_turn(start):
    FakeEngine.script = {("a", "t1"): [NoFreeQuota(MODEL, None)] * 5}
    collector = start(families={"a": "da"})
    assert collector.run() is None
    rests = [e for e in events(collector) if e["kind"] == "rest"]
    assert [e["reason"] for e in rests] == ["no free quota for this model"] * 5
    assert rests[0]["until"] == "2027-01-03T02:00:00Z", "it asks again after six hours"
    assert all(row["status"] == "done" for row in collector.queue.rows()), "no number of refusals ends a turn"


def taken_over(collector: Collector, clock: Clock, other: Queue) -> None:
    """While the first turn was played, its lease ran out and another process took the job."""
    renew, waiting = collector.queue.renew, [True]

    def too_late(claim, lease):
        if waiting:
            waiting.pop()
            clock.at += timedelta(seconds=lease + 1)
            assert other.claim(MODEL, "another process", lease).job.id == claim.job.id
        renew(claim, lease)

    collector.queue.renew = too_late


def test_who_was_too_slow_writes_no_result(start, tmp_path):
    collector = start(families={"a": "da"})
    taken_over(collector, start.clock, Queue(tmp_path / "q.sqlite3", start.clock.seconds))
    begin = start.clock.at
    assert collector.run() is None
    discarded, first = (next(e for e in events(collector) if e["kind"] == kind) for kind in ("discarded", "finished"))
    assert discarded["job"] == first["job"] == f"{MODEL}/a.r1.t1"
    assert datetime.fromisoformat(first["at"]) - begin > timedelta(seconds=2 * LEASE), \
        "the job is free again only when the other process has let its lease run out, too"
    assert [node for _, node, _ in FakeEngine.seen] == ["t1", "t1", "t2"]


def test_the_first_result_of_a_turn_counts(start):
    collector = start(families={"a": "da"})
    job, renew = f"{MODEL}/a.r1.t1", collector.queue.renew

    def somebody_else_finishes(claim, lease):
        if claim.job.id == job:
            write_json(collector.record_path(job), {"state": "theirs"}, exclusive=True)
        renew(claim, lease)

    collector.queue.renew = somebody_else_finishes
    begin = start.clock.at
    assert collector.run() is None
    assert start.clock.at - begin < timedelta(seconds=LEASE), "the next turn starts at once from the other result"
    assert json.loads(collector.record_path(job).read_text()) == {"state": "theirs"}
    assert FakeEngine.seen == [("a", "t1", None), ("a", "t2", "theirs")]
    assert [e["job"] for e in events(collector) if e["kind"] == "discarded"] == [job]


def test_a_long_turn_keeps_its_lease(start, tmp_path, capsys):
    collector, clock = start(families={"a": "da"}), start.clock
    other = Queue(tmp_path / "q.sqlite3", clock.seconds)
    claim = collector.queue.claim(MODEL, "me", LEASE)
    lost = Claim(Job(MODEL, "a", 1, "t2"), "me", None, None)  # Somebody else has it, which the worker will find out.
    renew, broken = collector.queue.renew, [sqlite3.OperationalError("database is locked")]

    def sometimes(held, lease):
        if broken:
            raise broken.pop()
        renew(held, lease)

    collector.queue.renew = sometimes
    collector._active = {"me": claim, "me, too": lost}
    end, wait = clock.at + timedelta(hours=2), collector.stop.wait
    collector.stop.wait = lambda seconds: wait(seconds) or clock.at > end
    Collector._keep_leases(collector)
    assert other.claim(MODEL, "another process", LEASE) is None
    said = capsys.readouterr().err
    assert "database is locked" in said and "LeaseLost" not in said
    clock.at += timedelta(seconds=LEASE + 1)
    assert other.claim(MODEL, "another process", LEASE).job == claim.job


def test_a_stop_is_heard_between_two_requests(start):
    collector = start()
    agent = collector.models[MODEL]
    agent._agent.reply = lambda *args: "a reply"
    assert agent.reply([], None, None, "key") == "a reply"
    collector.stop.set()
    with pytest.raises(Interrupted):
        agent.reply([], None, None, "key")


def test_trouble_with_the_log_ends_no_worker(start):
    collector = start()
    log, broken = collector.log, [OSError("no space left on device")]

    def sometimes(kind, **fields):
        if kind == "finished" and broken:
            raise broken.pop()
        log(kind, **fields)

    collector.log = sometimes
    FakeEngine.script = {("a", "t1"): [OSError("x")]}
    assert collector.run() is None
    assert all(row["status"] == "done" for row in collector.queue.rows())


def test_trouble_with_the_queue_ends_no_worker(start, capsys):
    collector = start()
    claim, broken = collector.queue.claim, [sqlite3.OperationalError("disk I/O error")]
    collector.queue.claim = lambda *args: (_ for _ in ()).throw(broken.pop()) if broken else claim(*args)
    assert collector.run() is None
    assert "disk I/O error" in capsys.readouterr().err
    assert all(row["status"] == "done" for row in collector.queue.rows())


def test_no_key_reaches_the_event_log(start, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key-0123456789")
    FakeEngine.script = {("a", "t1"): [ValueError("Invalid header value b'not-a-real-key-0123456789'")]}
    collector = start()
    assert collector.run() is None
    assert "not-a-real-key" not in (collector.folder / "events.jsonl").read_text()
    assert "[REDACTED]" in next(e["error"] for e in events(collector) if e["kind"] == "infra_error")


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
    use_up(collector, ALLOWLIST[MODEL].rpd - 41)
    assert collector._may_work(MODEL, 1)
    use_up(collector, 1)
    assert collector._may_work(MODEL, 0) and not collector._may_work(MODEL, 1)


def test_rest_after_a_daily_limit():
    reset = datetime(2027, 1, 3, 8, tzinfo=UTC)
    assert quota_rest(NIGHT) == reset + timedelta(minutes=3)
    late = reset + timedelta(minutes=10)
    assert quota_rest(late) == late + timedelta(hours=1), "a reset can arrive late, so ask again soon"
    much_later = reset + timedelta(hours=5)
    assert quota_rest(much_later, 30, 500) == much_later + timedelta(hours=1), "nobody used 500 requests yet"
    assert quota_rest(much_later, 480, 500) == reset + timedelta(days=1, minutes=3)


def test_every_turn_of_the_tree_can_be_a_job():
    for node in NODES:
        job = Job(MODEL, "a", 1, node)
        assert (job.parent is None) == (node == "t1")
