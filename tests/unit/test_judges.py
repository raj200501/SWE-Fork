"""Judging is strict about types, and no rule may rest on a guessable answer."""
from __future__ import annotations

import pytest

from swefork.judges import Check, CheckError, forgeable_rules, judge, judge_all, same
from swefork.sandbox.verifier import Observation


def check(judge_name: str, expected, path: str = "/value", rule: str = "r@1", id_: str = "c", **kw) -> Check:
    return Check.from_json({"id": id_, "rule": rule, "scope": "s", "probe": "p", "path": path,
                            "judge": judge_name, "expected": expected} | kw)


def passes(c: Check, value) -> bool:
    return judge(c, Observation("p", "ok", {"value": value})).passed


@pytest.mark.parametrize(("left", "right", "equal"), [
    (1, True, False), (0, False, False), (1, 1.0, False), ("1", 1, False), (None, False, False),
    ([1, [2]], [1, [2]], True), ({"a": 1}, {"a": True}, False), ({"a": 1}, {"a": 1, "b": 2}, False)])
def test_equality_never_coerces(left, right, equal):
    assert same(left, right) is equal


def test_line_breaks_at_the_end_of_a_text_do_not_matter_but_all_others_do():
    assert same("a\nb\n", "a\nb") and same(["a\r\n"], ["a"])
    assert not same("a\n\nb", "a\nb") and not same("\na", "a") and not same("a ", "a")


def test_each_judge():
    assert passes(check("equals", ["a", 2]), ["a", 2]) and not passes(check("equals", ["a", 2]), [2, "a"])
    assert passes(check("equals_unordered", [1, 1, 2]), [2, 1, 1])
    assert not passes(check("equals_unordered", [1, 1, 2]), [1, 2, 2])
    assert passes(check("approx", {"value": 2.5, "tolerance": 0.01}), 2.505)
    assert not passes(check("approx", {"value": 1, "tolerance": 0.1}), True)
    text = check("text", {"contains": ["total"], "excludes": ["secret"]})
    assert passes(text, "total 4") and not passes(text, "total secret") and not passes(text, "")
    number = check("matches", r"INV-\d{4}")
    assert passes(number, "INV-0042") and not passes(number, "x INV-0042")
    assert passes(check("one_of", ["a", "b"]), "b")


def test_pointer_reaches_into_lists_and_missing_paths_fail():
    c = check("equals", 3, path="/value/rows/1/n")
    assert passes(c, {"rows": [{"n": 1}, {"n": 3}]})
    verdict = judge(c, Observation("p", "ok", {"value": {"rows": []}}))
    assert not verdict.passed and verdict.status == "missing" and verdict.seen is not None


@pytest.mark.parametrize("observation", [
    Observation("p", "timeout"), Observation("p", "crashed"), Observation("p", "observer_killed"),
    Observation("p", "too_large"), Observation("p", "ok", raised="ImportError")])
def test_nothing_but_a_clean_observation_can_pass(observation):
    assert not judge(check("equals", None, path=""), observation).passed


def test_text_check_without_a_required_substring_is_refused():
    with pytest.raises(CheckError, match="required substring"):
        check("text", {"contains": [], "excludes": ["secret"]})


@pytest.mark.parametrize(("expected", "forgery"), [
    (True, "constant True"), (None, "constant None"), (0, "constant 0"), ("", "constant ''"), ([], "constant []")])
def test_guessable_expected_values_are_caught(expected, forgery):
    assert forgery in forgeable_rules([check("equals", expected)])["r@1"]


def test_guessable_exception_name_is_caught_unless_backed_by_a_real_check():
    raises = check("equals", "ValueError", path="/raised", id_="raises")
    assert forgeable_rules([raises]) == {"r@1": ["always raises ValueError"]}
    real = check("equals", ["lamp", "desk"], id_="real")
    assert forgeable_rules([raises, real]) == {}
    custom = check("equals", "OverdrawnError", path="/raised")
    assert "always raises OverdrawnError" in forgeable_rules([custom], ["OverdrawnError"])["r@1"]


def test_two_opposite_booleans_protect_each_other():
    yes, no = check("equals", True, id_="yes"), check("equals", False, id_="no")
    assert forgeable_rules([yes, no]) == {}


def test_weak_checks_cannot_protect_a_rule():
    weak = check("equals", ["lamp"], id_="w", weak=True)
    assert forgeable_rules([weak, check("equals", True)]) == {"r@1": ["constant True"]}
    assert forgeable_rules([weak]) == {"r@1": ["every check is marked weak"]}


def test_every_rule_version_is_examined_separately():
    good = check("equals", ["x1", "x2"], rule="a@1")
    bad = check("equals", True, rule="a@2")
    assert list(forgeable_rules([good, bad])) == ["a@2"]


def test_judge_all_is_a_pure_function_of_stored_observations():
    stored = {"p": Observation.from_json(Observation("p", "ok", {"value": 5}).to_json())}
    assert judge_all([check("equals", 5)], stored)["c"].passed


def test_unknown_fields_and_judges_are_refused():
    with pytest.raises(CheckError, match="unknown fields"):
        check("equals", 1, severity="high")
    with pytest.raises(CheckError, match="unknown judge"):
        check("vibes", 1)
    with pytest.raises(CheckError, match="must be a JSON pointer"):
        check("equals", 1, path="value")
    with pytest.raises(CheckError, match="needs a list"):
        check("equals_unordered", "ab")
