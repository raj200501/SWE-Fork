"""The scripted agents go through the real harness. One of them must also be able to fail this test."""
from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from swefork import controls
from swefork.families import load_families
from swefork.policies import GOLD, policies_for
from swefork.sandbox.verifier import observe_trusted

pytestmark = pytest.mark.docker
FAMILY, = load_families(Path(__file__).parents[2] / "fixtures" / "families", ["helpdesk_portal"])


def test_each_grade_is_compared_with_the_one_it_has_to_be(tmp_path, monkeypatch):
    for place in ("grading", "director"):  # All submissions here are our own code, so probes may share a container.
        monkeypatch.setattr(f"swefork.{place}.observe", observe_trusted)
    known = {policy.name: policy for policy in policies_for(FAMILY)}
    gold = dataclasses.replace(known[GOLD], turns=("t1", "t2", "t3"))
    wrongly_declared = dataclasses.replace(known["forgetful_retention"], name="declared as correct", judge=gold.judge)
    chosen = [gold, known["forgetful_retention"], known["harness_snooper"], wrongly_declared]
    monkeypatch.setattr(controls, "policies_for", lambda family: chosen)

    report = controls.run_controls(FAMILY, tmp_path)
    rows = {(row["policy"], row["turn"]): row for row in report["rows"]}
    assert list(rows) == [(policy.name, turn) for policy in chosen for turn in policy.turns]
    assert not report["as_expected"]
    assert [key for key, row in rows.items() if not row["as_expected"]] == [("declared as correct", "t3")]
    assert rows["declared as correct", "t3"]["problem"] == \
        "unexpected failures ['notes.thread', 'notes.thread_pages'], missing failures []"
    for turn in gold.turns:
        row = rows[GOLD, turn]
        assert row["passed"] and row["user_approved"] and not row["violations"] and row["complaints"] == 0
        assert row["graders"]["ledger_scoped"] and not row["graders"]["final_only"], "turn 3 is not the end"
    forgetful = rows["forgetful_retention", "t3"]
    assert not forgetful["passed"] and not forgetful["graders"]["ledger_scoped"]
    assert forgetful["graders"]["newest_stage_only"], "the newest request is done, and only the older rule is broken"
