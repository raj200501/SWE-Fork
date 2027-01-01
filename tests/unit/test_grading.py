"""What each simpler grader gets wrong, shown on the development family."""
from __future__ import annotations

from pathlib import Path

import pytest

from swefork import grading
from swefork.families import load_families
from swefork.grading import GRADERS, grade, observe_user, passes_under
from swefork.judges import Verdict
from swefork.sandbox.tree import File

FAMILY, = load_families(Path(__file__).parents[2] / "fixtures" / "families", ["helpdesk_portal"])
REPLACED, DETAIL = "notes.digest_managed", "order.open_first"


def accepted_by(node: str, *failing: str) -> set[str]:
    """Graders that accept a submission at ``node`` in which exactly these checks fail."""
    verdicts = {check: Verdict(check, check not in failing, "ok") for check in FAMILY.checks}
    ledger = FAMILY.ledger_at(node)
    return {name for name in GRADERS if passes_under(name, FAMILY, ledger, node, verdicts)}


def test_grade_separates_wrong_work_from_what_was_never_said():
    verdicts = {check: Verdict(check, check not in (DETAIL, "digest.day"), "ok") for check in FAMILY.checks}
    result = grade(FAMILY, FAMILY.ledger_at("t4.no_reminder"), verdicts)
    assert result.violations == {"digest.day"} and not result.passed
    assert result.inaccessible == {DETAIL: False}


def test_after_an_exception_the_old_behavior_has_to_be_gone():
    everything = {check: Verdict(check, True, "ok") for check in FAMILY.checks}
    assert grade(FAMILY, FAMILY.ledger_at("t5.superseded"), everything).violations == {REPLACED}


@pytest.mark.parametrize(("node", "failing", "fooled_into_accepting"), [
    ("t3", ["notes.thread"], "newest_stage_only"),          # A rule from an earlier turn was forgotten.
    ("t4.no_reminder", ["notes.digest"], "newest_stage_only")])
def test_looking_at_the_newest_request_only_misses_regressions(node, failing, fooled_into_accepting):
    accepted = accepted_by(node, *failing)
    assert fooled_into_accepting in accepted and "ledger_scoped" not in accepted


def test_never_retiring_a_test_rejects_correct_work_after_an_exception():
    accepted = accepted_by("t5.superseded", REPLACED)
    assert "ledger_scoped" in accepted and "cumulative_nonretiring" not in accepted


def test_grading_what_was_never_said_rejects_work_that_followed_every_request():
    accepted = accepted_by("t4.no_reminder", DETAIL)
    assert "ledger_scoped" in accepted and "ignore_disclosure" not in accepted


def test_the_final_tests_reject_correct_work_at_an_earlier_checkpoint():
    later = [check.id for check in FAMILY.checks.values()
             if FAMILY.rules[check.binding.rule].role in ("t4", "small_part", "exception", "detail")]
    accepted = accepted_by("t3", *later)
    assert "ledger_scoped" in accepted and "final_only" not in accepted


def test_the_user_tries_the_program_with_their_own_sample_data(monkeypatch):
    """Otherwise the user would complain about correct work if the agent had added a record to play with."""
    tried = []
    monkeypatch.setattr(grading, "observe", lambda workspace, source, probes: tried.append(workspace))
    (sample, original), = FAMILY.sample_data.items()
    assert sample == "data/sample.json"
    observe_user(FAMILY, FAMILY.start.overlay({sample: File(b"{}"), "data/more.json": File(b"1")}))
    observe_user(FAMILY, FAMILY.start.overlay({"data": File(b"")}, delete=["data"]))
    assert tried[0][sample] == original and "data/more.json" in tried[0], "what the program may need stays"
    assert tried[1].files() == FAMILY.start.files()
