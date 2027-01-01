"""Readers say whether an agent thought of the rule, without knowing the model, the branch or the grade."""
from __future__ import annotations

import pytest
from test_analysis import FAMILY, GEMMA, LITE, look, one, plain_verdicts  # noqa: F401

from swefork.analysis import analyze as analysis
from swefork.analysis.reasoning import SILENT, UNSURE, VERDICTS, choose, run, settle, written
from swefork.analysis.second_look import job_of
from swefork.util.jsonio import read_json, write_json

DIGEST = {"notes.digest"}
FOLLOW, PART = VERDICTS[:2]


def spoke(attempt, *thoughts: str):
    """Adds what the model wrote, a tool call with code, and the result of the call."""
    call = {"functionCall": {"name": "run_bash", "args": {"command": "python3 - <<'E'\nsecret_code()\nE"}}}
    attempt.record["message"] = FAMILY.message(attempt.node)
    answer = {"functionResponse": {"name": "run_bash", "response": {"text": "what it printed"}}}
    attempt.record["conversation"] += [
        {"role": "model", "parts": [*({"text": text, "thought": True} for text in thoughts), call]},
        {"role": "user", "parts": [answer]}]
    return attempt


@pytest.fixture
def turns():
    return [spoke(one("t4.no_reminder", look("t4.no_reminder", DIGEST), model=GEMMA), "Staff notes stay\n  inside."),
            spoke(one("t4.placebo", model=GEMMA), "I only need the day."),
            spoke(one("t4.no_reminder", look("t4.no_reminder", DIGEST), model=GEMMA, rep=2), "Let me see."),
            spoke(one("t4.explicit_reminder", model=GEMMA), "The user repeats the rule."),
            spoke(one("t4.no_reminder", model=LITE)), spoke(one("t3", model=GEMMA), "Pages."),
            spoke(one("t4.placebo", look("t4.placebo", (), how="context_cap"), model=GEMMA, rep=2), "Too long.")]


def test_only_readable_turns_without_the_reminder_are_read(turns):
    chosen = choose(turns, 1)[FAMILY.slug]
    assert sorted(map(job_of, chosen)) == sorted(map(job_of, turns[:3]))
    assert choose(turns, 1, map(job_of, chosen)) == {}
    assert list(written(turns[0])) == ["Staff notes stay\n  inside.", "[calls run_bash python3 - <<'E']"]


@pytest.mark.parametrize(("verdicts", "result"), [
    ((), None), ((FOLLOW,), None), ((FOLLOW, SILENT), None), ((FOLLOW, FOLLOW), FOLLOW),
    ((FOLLOW, SILENT, SILENT), SILENT), ((FOLLOW, PART, SILENT), UNSURE)])
def test_two_readers_have_to_agree(verdicts, result):
    assert settle(verdicts) == result


def test_a_round_from_the_folder_to_the_table(turns, tmp_path):
    folder, key, report = tmp_path / "out", tmp_path / "key.json", tmp_path / "report.json"

    def step(action: str) -> str:
        return run(action, turns, 1, folder, key, report)

    def read(name: str, *given: str, **more: str) -> None:
        """One verdict for each of the turns above, in the order of this list."""
        said = {}
        for attempt, verdict in zip(turns, given, strict=False):
            case, = (case for case, job in cases.items() if job == job_of(attempt))
            passage = "" if verdict == SILENT else more.get("passage", "*Staff notes* stay inside.")
            said[case.split("/")[1]] = {"verdict": verdict, "passage": passage, "reason": "I read it."}
        write_json(folder / FAMILY.slug / f"verdicts-{name}.json", said)

    assert step("hand-out").startswith("3 cases")
    cases = read_json(key)
    for path in folder.rglob("*.md"):
        text = path.read_text()
        assert FAMILY.parts["t2_rule"].strip() in text and FAMILY.message("t4.placebo").strip() in text
        assert not any(word in text for word in (GEMMA, "no_reminder", "placebo", "secret_code", "what it printed"))
    with pytest.raises(ValueError, match="not finished"):
        step("hand-out")

    read("a", FOLLOW, SILENT, SILENT)
    assert step("collect").count("case-") == 3, "one reader is not enough"
    read("b", PART, SILENT, SILENT)
    first = next(case for case, job in cases.items() if job == job_of(turns[0]))
    assert step("collect").split("\n")[1:] == [first] and not report.exists()
    for passage in ("Nobody wrote this.", FAMILY.parts["t2_rule"].strip()[:60]):
        read("c", FOLLOW, passage=passage)
        with pytest.raises(ValueError, match="did not write this passage"):
            step("collect")
    read("c", "follows it")
    with pytest.raises(ValueError, match="needs a reason and one of"):
        step("collect")
    read("c", FOLLOW)
    assert step("collect") == "3 turns, the first two readers agree on 2" and not key.exists()

    rows = {row["job"]: row for row in read_json(report)["rows"]}
    assert {job: row["verdict"] for job, row in rows.items()} == {
        job_of(a): verdict for a, verdict in zip(turns, (FOLLOW, SILENT, SILENT), strict=False)}
    assert step("hand-out") == "nothing new to read" and not key.exists()
    found = analysis.thought_of_the_rule(turns, rows)
    assert [found[k] for k in ("turns", "broken", "without_any", "not_read_yet")] == [3, 2, 0, 0]
    assert found["agreed"]["hits"] == 2 and found["said"][PART]["turns"] == 0
    assert [(found["said"][v]["turns"], found["said"][v]["followed"]["hits"], found["said"][v]["of_broken"]["hits"])
            for v in (FOLLOW, SILENT)] == [(1, 0, 1), (2, 1, 1)]
    assert analysis.thought_of_the_rule([a for a in turns if a.model == LITE], rows) == {"not_read_yet": 0}
    assert analysis.thought_of_the_rule(turns, {}) == {"not_read_yet": 3}
    more = [*turns, spoke(one("t4.placebo", model=GEMMA, rep=3)), spoke(one("t4.placebo", model=GEMMA, rep=4), "Hm.")]
    found = analysis.thought_of_the_rule(more, rows)
    assert [found[k] for k in ("turns", "without_any", "not_read_yet")] == [3, 1, 1]
