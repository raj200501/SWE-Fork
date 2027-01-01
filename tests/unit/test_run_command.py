"""Collection starts only if everything behind a result can be looked up later."""
from __future__ import annotations

import subprocess

import pytest

from swefork import cli
from swefork.util.jsonio import append_line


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
        subprocess.run([*git, "commit", "-qm", "x"], check=True)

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
