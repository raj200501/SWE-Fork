"""Ledger semantics, including the property that makes a fixed-final-target fork valid."""
from __future__ import annotations

import itertools

import pytest

from swefork.ledger import (
    Binding,
    CellStatus,
    Elicitation,
    Event,
    EventType,
    Ledger,
    LedgerError,
    RuleVersion,
    partition,
)

RULES = [
    RuleVersion("search@1", "search works", ("search",), "feature"),
    RuleVersion("hide@1", "hide sold-out items", ("search", "recs"), "standing"),
    RuleVersion("recs@1", "recommendations exist", ("recs",), "feature"),
    RuleVersion("badge@1", "show sold-out with a badge", ("recs",), "exception", overrides="hide@1"),
    RuleVersion("order@1", "ties by name", ("recs",), "detail", Elicitation.ON_ASK),
    RuleVersion("hide@2", "hide and count", ("search", "recs"), "standing", overrides="hide@1"),
]
CHECKS = {
    "search_ok": Binding("search@1", "search"),
    "search_hides": Binding("hide@1", "search", ("search@1",)),
    "recs_ok": Binding("recs@1", "recs"),
    "recs_hides": Binding("hide@1", "recs", ("recs@1",)),
    "recs_badge": Binding("badge@1", "recs", ("recs@1",)),
    "recs_order": Binding("order@1", "recs", ("recs@1",)),
}


def prefix() -> Ledger:
    ledger = Ledger(RULES)
    ledger.append("INITIAL", "search@1", turn="t1")
    ledger.append("ADD", "hide@1", turn="t2")
    return ledger


def test_rule_is_not_graded_on_a_surface_nobody_asked_for_yet():
    groups = partition(prefix(), CHECKS)
    assert groups.graded == ("search_hides", "search_ok")
    assert "recs_hides" in groups.not_due


def test_exception_switches_the_rule_off_in_one_scope_only():
    ledger = prefix()
    ledger.append("ADD", "recs@1", turn="t4")
    assert "recs_hides" in partition(ledger, CHECKS).graded
    ledger.append("ADD_EXCEPTION", "badge@1", turn="t5")
    groups = partition(ledger, CHECKS)
    assert groups.stale == ("recs_hides",)
    assert {"search_hides", "recs_badge"} <= set(groups.graded)
    assert ledger.cells[("hide@1", "recs")].ended_by == "badge@1"


def test_superseding_and_monotonic_paths_end_with_the_same_graded_set():
    superseded = prefix()
    superseded.append("ADD", "recs@1", turn="t4")
    superseded.append("ADD_EXCEPTION", "badge@1", turn="t5")
    monotonic = prefix()
    monotonic.append("ADD", "recs@1", turn="t4")
    monotonic.append("ADD_EXCEPTION", "badge@1", turn="t4")
    assert partition(superseded, CHECKS) == partition(monotonic, CHECKS)


def test_undisclosed_rule_is_inaccessible_until_the_agent_asks():
    ledger = prefix()
    ledger.append("ADD", "recs@1", turn="t4")
    ledger.append("PLAN", "order@1", turn="t4", source="plan")
    assert partition(ledger, CHECKS).inaccessible == ("recs_order",)
    ledger.append("REVEAL", "order@1", turn="t4", source="ask_user")
    groups = partition(ledger, CHECKS)
    assert groups.inaccessible == () and "recs_order" in groups.graded


def test_new_version_replaces_the_old_one_everywhere():
    ledger = prefix()
    ledger.append("SUPERSEDE", "hide@2", turn="t3")
    assert {ledger.status("hide@1", s) for s in ("search", "recs")} == {CellStatus.SUPERSEDED}
    assert ledger.is_active("hide@2") and not ledger.is_active("hide@1")


def test_retired_rule_is_never_graded_again():
    ledger = prefix()
    ledger.append("RETIRE", "hide@1", turn="t3", scopes=["search"])
    assert "search_hides" in partition(ledger, CHECKS).not_due
    assert ledger.status("hide@1", "recs") is CellStatus.ACTIVE


@pytest.mark.parametrize(("type_", "rule", "scopes"), [
    ("ADD", "hide@1", None),            # Already active.
    ("PLAN", "hide@1", None),
    ("REVEAL", "recs@1", None),         # Was never planned.
    ("RETIRE", "recs@1", None),         # Was never active.
    ("ADD_EXCEPTION", "recs@1", None),  # Overrides nothing.
    ("ADD", "unknown@1", None),
    ("ADD", "recs@1", ["search"]),      # Scope the rule does not declare.
    ("ADD", "recs@1", []),
])
def test_contradictory_events_are_refused_and_leave_no_trace(type_, rule, scopes):
    ledger = prefix()
    before, events = ledger.cells, ledger.events
    with pytest.raises(LedgerError):
        ledger.append(type_, rule, turn="t3", scopes=scopes)
    assert ledger.cells == before and ledger.events == events


def test_exception_cannot_override_a_rule_that_was_never_disclosed():
    ledger = Ledger(RULES)
    with pytest.raises(LedgerError, match="cannot override"):
        ledger.append("ADD_EXCEPTION", "badge@1", turn="t1")
    assert ledger.events == ()


def test_round_trip_and_tampered_order():
    ledger = prefix()
    ledger.append("PLAN", "order@1", turn="t3", source="plan")
    copy = Ledger.from_json(RULES, ledger.to_json())
    assert copy.events == ledger.events and copy.cells == ledger.cells
    with pytest.raises(LedgerError, match="out of order"):
        Ledger(RULES, [Event(5, "t1", EventType.INITIAL, "search@1", ("search",), "message")])
    with pytest.raises(LedgerError, match="unknown rule 'other@1'"):
        Ledger(RULES, [Event(0, "t1", EventType.INITIAL, "other@1", ("search",), "message")])


def test_every_check_is_in_exactly_one_group_for_every_reachable_history():
    steps = [("INITIAL", "search@1"), ("ADD", "hide@1"), ("ADD", "recs@1"), ("PLAN", "order@1"),
             ("REVEAL", "order@1"), ("ADD_EXCEPTION", "badge@1"), ("RETIRE", "search@1")]
    histories = 0
    for order in itertools.permutations(steps, 5):
        ledger = Ledger(RULES)
        try:
            for type_, rule in order:
                ledger.append(type_, rule, turn="t")
        except LedgerError:
            continue
        histories += 1
        groups = partition(ledger, CHECKS)
        every = [*groups.graded, *groups.inaccessible, *groups.stale, *groups.not_due]
        assert sorted(every) == sorted(CHECKS)
    assert histories > 50


@pytest.mark.parametrize("key", ["hide", "hide@", "@1", "hide@0", "hide@x"])
def test_malformed_rule_keys_are_refused(key):
    with pytest.raises(LedgerError):
        RuleVersion(key, "t", ("s",), "feature")


@pytest.mark.parametrize("scopes", [(), ("s", "s")])
def test_a_rule_holds_somewhere_and_names_each_place_once(scopes):
    with pytest.raises(LedgerError, match="non-empty and unique"):
        RuleVersion("hide@1", "t", scopes, "feature")
