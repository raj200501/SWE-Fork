"""Checks are judged again by somebody who cannot tell the model or the branch."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from test_analysis import FAMILY, GEMMA, LITE, STALE, look, one, plain_verdicts  # noqa: F401

from swefork.analysis.second_look import (
    ACCEPTED_PER_FAMILY,
    NO_CHECK,
    asked_for,
    case,
    choose,
    job_of,
    open_points,
    run,
    settled,
    take_verdicts,
)
from swefork.checkpoints import Store
from swefork.sandbox.tree import File, Tree
from swefork.util.jsonio import read_json, write_json

ROOT = Path(__file__).parents[2]
DIGEST = {"notes.digest"}


@pytest.fixture
def turns(monkeypatch):
    monkeypatch.setattr(Store, "get_tree", lambda self, name: Tree({
        "workspace/helpdesk/digest.py": File(b"def daily_digest(): ...\n"), "workspace/.git/HEAD": File(b"ref"),
        "home/secret": File(b"x")}))
    objects = look("t4.neutral_bug", (), approved=False)
    objects["user"] |= {"visible": {"user.thread": True, "user.columns": False},
                        "observations": {"columns": {"value": {"value": [5, 7]}}}}
    return [one("t4.no_reminder", look("t4.no_reminder", DIGEST)), one("t4.placebo", model=GEMMA),
            one("t4.neutral_bug", objects),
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


def test_the_order_of_the_exception_does_not_show_in_the_changes(monkeypatch):
    trees = {"three": "a = 1\n", "four": "a = 1\nb = 2\n", "five": "a = 1\nb = 2\nc = 3\n"}
    monkeypatch.setattr(Store, "get_tree", lambda self, name: Tree({"workspace/x.py": File(trees[name].encode())}))
    for fourth, fifth in (("t4.explicit_reminder", "t5.superseded"), ("t4.monotonic", "t5.monotonic")):
        third = one("t3", look("t3", (), tree="three"))
        before = one(fourth, look(fourth, (), tree="four"), before=third)
        page = case(one(fifth, look(fifth, (), tree="five"), before=before), Store(Path("unused")), 1)
        assert "has changed since turn 3" in page and "+b = 2" in page and "+c = 3" in page


def test_every_failed_check_is_handed_out_once_and_unfair_examples_are_not(turns):
    chosen = choose(turns, 1)[FAMILY.slug]
    points = [point for a in chosen for point in open_points(a)]
    assert set(points) == DIGEST | {"digest.day", STALE, NO_CHECK, "the user: user.columns"}, (
        "not the scripted turn, and not the new conversation")
    assert points.count(NO_CHECK) == 1 <= ACCEPTED_PER_FAMILY, "turn 3 is too early"
    known = [{"family": FAMILY.slug, "check": point, "job": job_of(a)} for a in chosen for point in open_points(a)]
    assert choose(turns, 1, known) == {}


def test_a_later_round_tops_up_the_faultless_work(turns):
    def known(attempts) -> list[dict]:
        return [{"family": FAMILY.slug, "check": point, "job": job_of(a)} for a in attempts for point in open_points(a)]

    first = choose(turns, 1)[FAMILY.slug]
    later = [one("t4.wrong_premise"), one("t4.wrong_premise", rep=2), one("t5.monotonic", model=GEMMA)]
    second = choose([*turns, *later], 1, known(first))[FAMILY.slug]
    assert len(second) == ACCEPTED_PER_FAMILY - 1 and second[0] in later
    assert choose([*turns, *later], 1, known([*first, *second])) == {}


def test_a_round_from_the_folder_to_the_report(turns, tmp_path):
    folder, key, report, left_out = (tmp_path / name for name in ("out", "key.json", "report.json", "left_out.json"))

    def step(action: str, to: Path = folder) -> str:
        return run(action, turns, Store(tmp_path / "s"), 1, to, key, report, left_out)

    def judge(**verdicts: str) -> None:
        """Every open point gets the usual verdict, except for the ones that are named."""
        def about(check: str) -> dict[str, str]:
            usual = ("work is right" if check == NO_CHECK else "other fault" if check.startswith("the user: ")
                     else "work is wrong")
            return {"verdict": verdicts.get(check.split(".")[-1], usual), "reason": f"I ran {check}."}
        write_json(folder / FAMILY.slug / "verdicts.json", {
            name.split("/")[1]: {check: about(check) for check in entry["checks"]}
            for name, entry in read_json(key).items()})

    assert step("hand-out").startswith(f"{len(read_json(key))} cases")
    for path in folder.rglob("*"):
        if path.is_file():
            text = path.read_text()
            assert not any(word in text for word in (LITE, GEMMA, "no_reminder", "superseded", "placebo"))
            assert ".git" not in path.parts and path.name != "secret"
    pages = [path.read_text() for path in folder.rglob("case.md")]
    assert sum("## No check failed" in page and FAMILY.standing.version.text in page for page in pages) == 1
    assert any("no longer" in page and STALE in page for page in pages)
    assert any("The user says: I still get rows" in page and "[5, 7]" in page for page in pages)
    with pytest.raises(ValueError, match="not finished"):
        step("hand-out", tmp_path / "other")

    judge(day="check is unfair", columns="unsure")
    assert step("collect").count(f"{FAMILY.slug}/case-") == 2 and not report.exists()
    assert not list(folder.glob("*/verdicts.json")), "the next judge must not see what the first one said"
    judge(day="message is misleading")
    step("collect")
    found = read_json(report)
    assert found["accepted"] == {"submissions": 1, "work is right": 1, "rule is broken": 0, "other fault": 0,
                                 "unsure": 0}
    assert found["objected"]["checks"] == found["objected"]["other fault"] == 1
    assert found["rejected"]["check is unfair"] == 1 and found["families"] == 1 and not key.exists()
    assert found["left_out"] == read_json(left_out) == {FAMILY.slug: "digest.day: check is unfair. I ran digest.day."}
    twice = {row["check"] for row in found["rows"] if len(row["judges"]) == 2}
    assert twice == {"digest.day", "the user: user.columns"}
    assert {row["job"].split("/")[0] for row in found["rows"]} <= {LITE, GEMMA}, "the report names them again"
    assert step("hand-out", tmp_path / "third").startswith("0 cases")


@pytest.mark.parametrize(("verdicts", "done"), [
    ([], False), (["work is wrong"], True), (["other fault"], True), (["unsure"], False),
    (["check is unfair"], False), (["check is unfair", "message is misleading"], True),
    (["check is unfair", "work is wrong"], False), (["check is unfair", "unsure", "work is wrong"], True),
    (["rule is broken", "unsure", "rule is broken"], True), (["unsure", "work is right"], True)])
def test_a_defect_needs_two_judges_who_agree(verdicts, done):
    assert settled([{"verdict": verdict, "reason": "x"} for verdict in verdicts]) is done


@pytest.mark.parametrize("answer", [
    {}, {"verdict": "work is right", "reason": "x"}, {"verdict": "unsure", "reason": ""}])
def test_every_check_needs_a_verdict_and_a_reason(tmp_path, answer):
    write_json(tmp_path / "f" / "verdicts.json", {"case-1": {"a.check": answer}})
    with pytest.raises(ValueError, match=r"no usable verdict about a\.check"):
        take_verdicts({"f/case-1": {"job": "m/f.r1.t2", "checks": {"a.check": []}}}, Path(tmp_path))


def test_a_judge_has_the_helpers_of_a_real_run():
    code = ("import runpy; space = runpy.run_path('scripts/try_case.py'); exec(space['helpers']()); "
            "print(observe(lambda: {1: 2.5}), observe(lambda: 1 / 0), load('json').__name__, WORKSPACE)")
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert done.stdout == "{'value': {'$pairs': [[1, 2.5]]}} {'raised': 'ZeroDivisionError'} json /tmp/work\n"
