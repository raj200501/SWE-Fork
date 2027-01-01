"""The claim checker must catch wrong, unknown and missing numbers. Otherwise it proves nothing."""
from __future__ import annotations

import json

import pytest

from swefork.paper.claims import (
    FORMATS,
    Claim,
    ClaimError,
    load_spec,
    numbers_to_read,
    unbacked_numbers,
    wrong_claims,
)


@pytest.fixture
def root(tmp_path):
    row = {"hits": 10, "n": 24, "rate": 10 / 24, "low": 0.2447, "high": 0.6117}
    (tmp_path / "r.json").write_text(json.dumps({
        "a": {"reuse": row}, "list": [5, 6], "lift": {"lift": -0.0421, "low": -0.1, "high": 0.013}, "p": 0.00042,
        "traces": {"count": 1824, "of": 3019, "share": 1824 / 3019, "low": 0.58, "high": 0.63}}))
    return tmp_path


def test_lookup_and_formats(root):
    def text(at: str, form: str) -> str:
        return Claim("r.json", at, form).text(root)

    assert text("a/reuse/rate", "percent") == "41.7%"
    assert text("a/reuse", "percent_ci") == "41.7% [24.5, 61.2]"
    assert text("a/reuse", "of") == "10 of 24" and text("a/reuse", "share") == "41.7% (10/24)"
    assert text("traces", "of") == "1,824 of 3,019" and text("traces", "percent_ci") == "60.4% [58.0, 63.0]"
    assert text("list/1", "int") == "6" and text("list", "length") == "2"
    assert text("lift", "points_ci") == "\u22124.2 [\u221210.0, +1.3]"
    assert text("p", "p") == "p < 0.001"
    assert FORMATS["points_size"](0.0824) == "8.2"
    assert FORMATS["points"](0.0004) == "0.0" and FORMATS["p"](0.0421) == "p = 0.042"
    assert FORMATS["p_value"](0.00042) == "<0.001" and FORMATS["p_value"](0.0421) == "0.042"
    assert FORMATS["pairs"]({"pairs": 1200, "families": 22}) == "1,200 (22)"
    assert FORMATS["disagree"]({"only_first": 3, "only_second": 2, "pairs": 1200}) == "5 of 1,200"
    assert FORMATS["number0"](1234.6) == "1,235"
    assert FORMATS["moment"]("2027-01-01T10:49:19Z") == "January 1, 2027, 10:49 UTC"
    assert FORMATS["int"](12345) == "12,345" and FORMATS["usd"](3.456) == "$3.46"


@pytest.mark.parametrize(("at", "form"), [("a/nothing", "percent"), ("list/7", "int"), ("a/reuse/rate", "int"),
                                          ("a/reuse", "percent"), ("p", "no_such_format")])
def test_bad_claims_are_errors(root, at, form):
    with pytest.raises(ClaimError):
        Claim("r.json", at, form).text(root)


def test_claim_names_must_work_as_tags(tmp_path):
    (tmp_path / "s.json").write_text(json.dumps({"two words": {"file": "r.json", "at": "p", "as": "p"}}))
    with pytest.raises(ClaimError, match="not a valid claim name"):
        load_spec(tmp_path / "s.json")


CLAIMS = {"x": "41.7%", "n": "24", "d": "\u22124.2", "ci": "41.7% [24.5, 61.2]"}


@pytest.mark.parametrize("text", [
    "Reuse was 41.7%<!--x--> here.", "**41.7%<!--x-->**", "a lift of \u22124.2<!--d--> points",
    "in 41.7% [24.5, 61.2]<!--ci--> of 24<!--n--> cases", "| 41.7%<!--x--> | 24<!--n--> |",
    "A sentence ends here.\n24<!--n--> families begin the next line."])
def test_correct_claims_pass(text):
    assert wrong_claims(text, CLAIMS) == [] and unbacked_numbers(text, CLAIMS) == []


@pytest.mark.parametrize(("text", "why"), [
    ("Reuse was 41.8%<!--x-->.", "the text says"),
    ("Reuse was 41.7%, as said<!--x-->.", "the text says"),
    ("Reuse was 141.7%<!--x-->.", "longer number"),
    ("Reuse was 1,24<!--n-->.", "longer number"),
    ("Reuse was \u221224<!--n-->.", "longer number"),
    ("Reuse was 24<!--n-->%.", "percent sign"),
    ("Reuse was 41.7%<!--y-->.", "unknown claim")])
def test_wrong_claims_are_found(text, why):
    assert [why in problem for problem in wrong_claims(text, CLAIMS)] == [True]


def test_a_line_may_break_within_a_name():
    found = unbacked_numbers("with Gemini\n3.1 and Gemini 3.11", {}, ["Gemini 3.1"])
    assert found == ["line 2: '3.11' in 'and Gemini 3.11'"]


@pytest.mark.parametrize("text", [
    "We ran 24 families.", "We ran twenty-four families.", "It was 41.7% of cases.", "Half of them failed.",
    "| 41.7% |", "24<!--n--> families and 7 others", "twice as often", "a hundred runs",
    "if p < alpha, 41.7% of them and q > beta"])
def test_numbers_without_a_claim_are_found(text):
    assert len(unbacked_numbers(text, CLAIMS)) >= 1


@pytest.mark.parametrize("text", [
    "## 3.2 Design", "as Figure 3 and Tables 2 and 4 show", "`max=20`", "```\n1 2 3\n```", "from T1 to T3, and H1",
    "[paper](https://arxiv.org/abs/2606.30573) of 2026", '<img width="40">', "One rule in one place",
    "Gemini 3.1 wrote", "1. first\n2. second",
    "<!-- begin references -->\n1. Some 100 tasks (2026).\n<!-- end -->",
    "<!-- begin table suite -->\n| At most 300 notes per day |\n<!-- end -->"])
def test_what_is_not_a_result_is_left_alone(text):
    assert unbacked_numbers(text, CLAIMS, ["Gemini 3.1"]) == []


def test_line_numbers_survive_the_filters():
    assert unbacked_numbers("```\n1\n```\n24<!--n-->\nbad 7", CLAIMS)[0].startswith("line 5:")


def test_numbers_that_nobody_checks_are_listed_for_reading():
    text = ("# Results of 24 families\n\nAll three models passed 41<!--n--> checks.\n\nSince 2026, `repeats=2` holds.\n"
            "\nNothing here.\n\n<!-- begin table main -->\n| Rounds to 2 places | 41<!--n--> |\n<!-- end -->\n"
            "\n<!-- begin references -->\nFour authors, 1999\n<!-- end -->\n")
    found = numbers_to_read(text, {"n": "41"})
    assert [line.split(" in ")[0] for line in found] == [
        "line 1: 24", "line 3: three", "line 5: 2026, 2", "line 10: 2"]
