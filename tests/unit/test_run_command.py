"""Collection starts only if everything behind a result can be looked up later."""
from __future__ import annotations

import json
import signal
import subprocess
from types import SimpleNamespace

import pytest

from swefork import cli, families
from swefork.engine import PROTOCOL, TurnLimits
from swefork.llm.guard import CONFIRM_VAR, KEY_VAR
from swefork.runner import collect
from swefork.sandbox import docker, verifier
from swefork.util.jsonio import append_line, write_json


@pytest.fixture
def project(tmp_path, monkeypatch):
    for name in ("src/swefork/engine.py", "fixtures/families/one/family.json", "fixtures/families/two/family.json",
                 "configs/plan.json"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("1")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "FAMILIES", tmp_path / "fixtures/families")
    git = ["git", "-C", str(tmp_path), "-c", "user.name=x", "-c", "user.email=x@example.org", "-c", "core.hooksPath="]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "start"], check=True)

    def commit() -> None:
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-qm", "x", "--allow-empty"], check=True)

    def reason(code: str = "aaaa", accept: bool = False, plan: str = "p1") -> str | None:
        return cli._reason_not_to_run(tmp_path / "configs/plan.json", plan, ["one"], tmp_path / "events.jsonl", code,
                                      accept)

    return tmp_path, commit, reason


def test_plan_tasks_and_code_have_to_be_committed(project):
    root, commit, reason = project
    assert "must be committed" in reason()
    commit()
    assert reason() is None
    for name in ("src/swefork/engine.py", "fixtures/families/one/family.json", "configs/plan.json"):
        (root / name).write_text("changed")
        assert name in reason()
        commit()
        assert reason() is None
    (root / "src/swefork/new.py").write_text("")
    assert "new.py" in reason()
    commit()
    (root / "fixtures/families/two/family.json").write_text("not part of this experiment")
    assert reason() is None


def test_a_restart_with_other_code_needs_a_decision(project):
    root, commit, reason = project
    commit()
    append_line(root / "events.jsonl", {"kind": "started", "code": "aaaa", "sha256": "p1"})
    append_line(root / "events.jsonl", {"kind": "finished"})
    assert reason("aaaa") is None
    assert "not the same as at the last start" in reason("bbbb")
    assert reason("bbbb", accept=True) is None


def test_a_plan_cannot_change_after_the_start(project):
    root, commit, reason = project
    commit()
    append_line(root / "events.jsonl", {"kind": "started", "code": "aaaa", "sha256": "p1"})
    assert reason(plan="p1") is None
    assert "another plan needs another name" in reason(plan="p2", accept=True)


@pytest.fixture
def run(project, monkeypatch, capsys):
    """``swefork run`` with a collector that only pretends. Returns the exit status and what was printed."""
    root, commit, _ = project
    monkeypatch.setattr(cli, "VAR", root / "var")
    monkeypatch.setattr(families, "load_families", lambda *_: [])
    monkeypatch.setattr(docker, "remove_leftovers", lambda: None)
    monkeypatch.setattr(verifier, "self_test", lambda: True)
    monkeypatch.setenv(CONFIRM_VAR, "1")
    monkeypatch.setenv(KEY_VAR, "x")

    def nobody(number: int, frame: object) -> None:
        raise AssertionError("nobody listens to this signal")

    handlers = {number: signal.signal(number, nobody) for number in (signal.SIGINT, signal.SIGTERM)}

    def go(left: int = 3, stop_at: str = "2999-01-01T00:00:00Z", end=lambda collector: None) -> tuple[int, str]:
        class Collector:
            def __init__(self, *_, stop, **__) -> None:
                self.stop, self.queue = stop, SimpleNamespace(unfinished=lambda: left)

            def run(self, commit: str, code: str) -> str | None:
                assert commit == cli._git("rev-parse", "HEAD") and code == cli._git("rev-parse", "HEAD:src/swefork")
                return end(self)

        monkeypatch.setattr(collect, "Collector", Collector)
        (root / "configs/plan.json").write_text(json.dumps({
            "name": "plan", "protocol": PROTOCOL, "seed": 1, "families": {"one": "x"}, "limits": vars(TurnLimits()),
            "models": [{"id": "gemini-3.1-flash-lite"}], "stop_at": stop_at,
            "stages": [{"name": "main", "reps": [1], "nodes": ["t1"]}]}))
        commit()
        status = cli.main(["run", str(root / "configs/plan.json")])
        said = capsys.readouterr()
        return status, (said.out + said.err).strip()

    yield go
    for number, handler in handlers.items():
        signal.signal(number, handler)


def test_the_exit_status_says_whether_a_later_start_can_help(run):
    """scripts/collect.sh starts again after 4, and after nothing else that is described here."""
    assert run(left=0) == (0, "finished, 0 turns left")
    assert run(stop_at="2027-01-01T00:00:00Z") == (0, "out of time, 3 turns left")
    assert run() == (4, "stopped early, 3 turns left")
    assert run(end=lambda collector: "a paid model answered") == (3, "halted: a paid model answered")


@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM])
def test_who_asks_it_to_stop_gets_an_orderly_end(run, number):
    def asked(collector) -> None:
        assert not collector.stop.is_set()
        signal.raise_signal(number)
        assert collector.stop.is_set(), "the workers look at this"

    assert run(end=asked) == (0, "asked to stop, 3 turns left")


def test_nothing_is_collected_without_permission_or_sandbox(run, project, monkeypatch):
    def never(collector) -> None:
        raise AssertionError("the collector has started")

    monkeypatch.setattr(verifier, "self_test", lambda: False)
    status, said = run(end=never)
    assert status == 4 and "the sandbox does not work" in said, "someone may repair it"
    write_json(project[0] / "var/HALT.json", {"reason": "a quota message without a free-tier label"})
    status, said = run(end=never)
    assert status == 3 and "a quota message without a free-tier label" in said
    monkeypatch.delenv(CONFIRM_VAR)
    status, said = run(end=never)
    assert status == 3 and f"{CONFIRM_VAR}=1 is required" in said
    (project[0] / "src/swefork/engine.py").write_text("not committed")
    assert cli.main(["run", str(project[0] / "configs/plan.json")]) == 2
