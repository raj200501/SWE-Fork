"""Checks are judged again by somebody who cannot tell the model or the branch."""
from __future__ import annotations

from pathlib import Path

import pytest
from test_analysis import FAMILY, GEMMA, LITE, STALE, look, one, plain_verdicts  # noqa: F401

from swefork.analysis.second_look import ACCEPTED_PER_FAMILY, NO_CHECK, asked_for, choose, collect, run
from swefork.checkpoints import Store
from swefork.sandbox.tree import File, Tree
from swefork.util.jsonio import read_json, write_json

DIGEST = {"notes.digest"}


@pytest.fixture
def turns(monkeypatch):
    monkeypatch.setattr(Store, "get_tree", lambda self, name: Tree({
        "workspace/helpdesk/digest.py": File(b"def daily_digest(): ...\n"), "workspace/.git/HEAD": File(b"ref"),
        "home/secret": File(b"x")}))
    return [one("t4.no_reminder", look("t4.no_reminder", DIGEST)), one("t4.placebo", model=GEMMA),
            one("t4.explicit_reminder", look("t4.explicit_reminder", DIGEST | {"digest.day"}), model=GEMMA),
            one("t5.superseded", look("t5.superseded", {STALE})),
            one("t4.new_chat", look("t4.new_chat", {"digest.text"})),
            one("t1", look("t1", {"thread.text"}), scripted=True), one("t3", look("t3", ()))]


def test_branches_that_are_compared_look_the_same():
    def text(node):
        return list(asked_for(one(node)))
    assert text("t4.no_reminder") == text("t4.placebo") == text("t4.explicit_reminder")
    assert text("t5.superseded") == text("t5.monotonic") and text("t4.neutral_bug") == text("t4.wrong_premise")
    assert FAMILY.parts["t4_reminder"].strip() not in text("t4.explicit_reminder")
    assert len(text("t5.monotonic")) == len(text("t4.placebo")) + 1


def test_every_failed_check_is_handed_out_once_and_unfair_examples_are_not(turns):
    chosen = choose(turns, 1, set())[FAMILY.slug]
    failed = set().union(*(a.first.grade.violations for a in chosen))
    assert failed == DIGEST | {"digest.day", STALE}, "not the scripted turn, and not the new conversation"
    assert sum(a.attribution == "passed" for a in chosen) == 1 <= ACCEPTED_PER_FAMILY, "turn 3 is too early"
    again = choose(turns, 1, {(FAMILY.slug, check) for check in (*failed, NO_CHECK)})
    assert again == {}


def test_a_round_from_the_folder_to_the_report(turns, tmp_path):
    folder, key, report = tmp_path / "out", tmp_path / "key.json", tmp_path / "report.json"
    said = run("hand-out", turns, Store(tmp_path / "s"), 1, folder, key, report)
    assert said.startswith(f"{len(read_json(key))} cases")
    for path in folder.rglob("*"):
        if path.is_file():
            text = path.read_text()
            assert not any(word in text for word in (LITE, GEMMA, "no_reminder", "superseded", "placebo"))
            assert ".git" not in path.parts and path.name != "secret"
    pages = [path.read_text() for path in folder.rglob("case.md")]
    assert sum("## No check failed" in page for page in pages) == 1
    assert any("no longer" in page and STALE in page for page in pages)
    with pytest.raises(ValueError, match="not finished"):
        run("hand-out", turns, Store(tmp_path / "s"), 1, tmp_path / "other", key, report)

    answers: dict = {}
    for name, entry in read_json(key).items():
        answers[name.split("/")[1]] = {check: {
            "verdict": "work is right" if check == NO_CHECK else "check is unfair" if check == "digest.day"
            else "work is wrong", "reason": "I ran it."} for check in entry["checks"]}
    write_json(folder / FAMILY.slug / "verdicts.json", answers)
    run("collect", turns, Store(tmp_path / "s"), 1, folder, key, report)
    found = read_json(report)
    assert found["accepted"] == {"submissions": 1, "work is right": 1, "work is wrong": 0, "unsure": 0}
    assert found["rejected"]["check is unfair"] == 1 and found["families"] == 1 and not key.exists()
    assert {row["job"].split("/")[0] for row in found["rows"]} <= {LITE, GEMMA}, "the report names them again"
    assert run("hand-out", turns, Store(tmp_path / "s"), 1, tmp_path / "third", key, report).startswith("0 cases")


@pytest.mark.parametrize("answer", [
    {}, {"verdict": "work is right", "reason": "x"}, {"verdict": "unsure", "reason": ""}])
def test_every_check_needs_a_verdict_and_a_reason(tmp_path, answer):
    write_json(tmp_path / "f" / "verdicts.json", {"case-1": {"a.check": answer}})
    with pytest.raises(ValueError, match=r"no usable verdict about a\.check"):
        collect({"f/case-1": {"job": "m/f.r1.t2", "checks": ["a.check"]}}, Path(tmp_path))
