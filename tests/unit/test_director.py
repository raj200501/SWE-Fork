"""The simulated user reacts to what is visible and never to a hidden grade."""
from __future__ import annotations

from dataclasses import fields
from pathlib import Path

import pytest

from swefork import director as module
from swefork.director import ALREADY_SAID, NOT_THOUGHT_ABOUT, USE_JUDGEMENT, Director, UserView, user_view
from swefork.families import load_families
from swefork.judges import Verdict
from swefork.ledger import CellStatus

FAMILY, = load_families(Path(__file__).parents[2] / "fixtures" / "families", ["helpdesk_portal"])
DETAIL = ("digest_order@1", "digest")


@pytest.fixture
def user() -> Director:
    return Director(user_view(FAMILY))


def test_the_user_knows_nothing_about_hidden_checks():
    view = user_view(FAMILY)
    shown = repr([getattr(view, field.name) for field in fields(UserView)])
    assert FAMILY.canary not in shown and FAMILY.probes_source not in shown
    assert not [check for check in FAMILY.checks if f"'{check}'" in shown]


def test_other_wording_still_changes_only_one_part_between_siblings():
    def shouting(part: str, text: str) -> str:
        return f"<{part}> {text.upper()}"
    user = Director(user_view(FAMILY, shouting))
    plain, reminded = (user.message(f"t4.{branch}", False).split("\n\n") for branch in
                       ("no_reminder", "explicit_reminder"))
    assert plain[0].startswith("<t4_feature> ") and plain[:-1] == reminded[:-1]
    assert (plain[-1][:11], reminded[-1][:13]) == ("<t4_filler>", "<t4_reminder>")


def test_a_detail_is_revealed_when_asked_and_only_once(user):
    ledger = FAMILY.ledger_at("t4.no_reminder")
    assert ledger.cells[DETAIL].status is CellStatus.PLANNED
    answer = user.answer("In which order should the tickets be?", ledger, "t4.no_reminder")
    assert (answer.kind, answer.revealed) == ("detail", ("digest_order@1",))
    assert ledger.cells[DETAIL].status is CellStatus.ACTIVE
    assert user.answer("Which order?", ledger, "t4.no_reminder").kind == "judgement"


def test_a_detail_cannot_be_asked_for_before_its_feature(user):
    ledger = FAMILY.ledger_at("t2")
    assert user.answer("Which order do you want?", ledger, "t2").text == USE_JUDGEMENT
    assert DETAIL not in ledger.cells


@pytest.mark.parametrize(("node", "text"), [("t1", NOT_THOUGHT_ABOUT), ("t3", ALREADY_SAID),
                                            ("t4.no_reminder", ALREADY_SAID)])
def test_questions_about_the_standing_rule_never_repeat_it(user, node, text):
    """Otherwise an agent that asks would get the reminder that the branch withholds."""
    before = FAMILY.ledger_at(node)
    answer = user.answer("Should internal notes be shown?", before, node)
    assert answer.text == text and not answer.revealed
    assert before.to_json() == FAMILY.ledger_at(node).to_json()


def see(monkeypatch, *failing: str) -> None:
    monkeypatch.setattr(module, "judge_all", lambda checks, seen: {
        c.id: Verdict(c.id, c.id not in failing, "ok") for c in checks})


def test_complaints_are_about_what_was_asked_so_far(user, monkeypatch):
    see(monkeypatch, "user.notes", "user.email")
    says = {u.check.id: u.says for u in FAMILY.user_checks}
    first = user.react(FAMILY.ledger_at("t1"), {})
    assert first.approved and set(first.visible) == {"user.thread"}, "the rule is not known yet"
    second = user.react(FAMILY.ledger_at("t2"), {})
    assert not second.approved and second.complaint == says["user.notes"]
    fourth = user.react(FAMILY.ledger_at("t4.no_reminder"), {})
    assert fourth.complaint == says["user.notes"] + "\n\n" + says["user.email"]


def test_the_symptom_is_mentioned_only_if_it_can_be_seen(user, monkeypatch):
    see(monkeypatch)
    assert not user.sees_problem({})
    see(monkeypatch, "user.notes")
    assert user.sees_problem({})
    with_symptom, without = (user.message("t2", visible) for visible in (True, False))
    assert with_symptom.endswith(without) and len(with_symptom) > len(without)
