"""Outcome definitions and the analysis, on hand-made episodes of the development family."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from swefork import cli
from swefork.analysis import analyze as analysis
from swefork.analysis import outcomes, scaling
from swefork.analysis.outcomes import Attempt, InconsistentResult, adapt, fix, keep, load_attempts, repaired, reuse
from swefork.analysis.transcript import transcript
from swefork.checkpoints import State, Store
from swefork.engine import PROTOCOL, TurnLimits
from swefork.families import load_families
from swefork.grading import grade
from swefork.judges import Verdict
from swefork.paper import contents
from swefork.paper import figures as draw
from swefork.runner.matrix import Matrix
from swefork.sandbox.tree import File, Tree
from swefork.trajectory import NODES, path_to
from swefork.util.jsonio import read_json, write_json

FAMILY, = load_families(Path(__file__).parents[2] / "fixtures" / "families", ["helpdesk_portal"])
LITE, GEMMA = "gemini-3.1-flash-lite", "gemma-4-26b-a4b-it"
STALE = "notes.digest_managed"  # Replaced by the exception, so the old behavior must go.
OLD_CSV_BUG = frozenset({"csv.comma", "csv.comma_and_quotes"})


@pytest.fixture(autouse=True)
def plain_verdicts(monkeypatch):
    """Stored observations are one fake probe that lists the failing checks."""
    def read(family, observations):
        failing = observations["fake"].value
        return {check: Verdict(check, check not in failing, "ok") for check in family.checks}
    monkeypatch.setattr(outcomes, "verdicts_for", read)


def look(node: str, failing, how="submitted", approved=True, second=None, tree="tree") -> dict:
    """One submission. ``second`` lists what fails when the same probes run again, if that differs."""
    ledger = FAMILY.ledger_at(node)
    failing = set(failing)
    if node.startswith("t5") or node == "t4.monotonic":  # Correct work has switched the old behavior off.
        failing ^= {STALE}
    result = grade(FAMILY, ledger, {c: Verdict(c, c not in failing, "ok") for c in FAMILY.checks})

    def seen(checks) -> dict:
        return {"fake": {"probe": "fake", "status": "ok", "value": sorted(checks)}}
    return {"how": how, "user": {"approved": approved}, "tree": tree, "hidden": {
        "observations": seen(failing), "repeats": [{} if second is None else seen(second)],
        "graded": result.graded, "stale": result.stale, "inaccessible": result.inaccessible}}


def turn(node: str, *looks: dict, model=LITE, rep=1, scripted=False, requests=5) -> dict:
    job = f"{model}/{FAMILY.slug}.r{rep}"
    above = NODES[node].parent
    return {"model": model, "family": FAMILY.slug, "family_digest": FAMILY.digest, "node": node, "rep": rep,
            "agent": {"kind": "scripted" if scripted else "gemini"}, "ledger": FAMILY.ledger_at(node).to_json(),
            "submissions": list(looks) or [look(node, ())], "parent_job": above and f"{job}.{above}",
            "parent": above and f"state:{job}.{above}", "state": f"state:{job}.{node}", "questions": [],
            "conversation": [{"role": "user", "parts": [{"text": "Please"}]}], "problem_was_visible": True,
            "spent": {"requests": requests, "tokens": 100, "tool_calls": 7},
            "steps": [{"prompt": 90_000, "cached": 50_000, "output": 2_000, "latency_ms": 1000}] * 2}


def one(node: str, *looks: dict, before: Attempt | None = None, **kw) -> Attempt:
    attempt = Attempt(turn(node, *looks, **kw), FAMILY)
    attempt.parent = before
    return attempt


# Measures


def test_fix_looks_only_at_the_standing_rule_and_only_at_the_first_submission():
    assert fix(one("t2"))
    assert fix(one("t2", look("t2", {"thread.text"}))), "another rule is another matter"
    assert not fix(one("t2", look("t2", {"notes.search"}, approved=False), look("t2", ()))), "helped by a complaint"


def test_a_correction_that_stops_at_the_example_of_the_user():
    everywhere, only_shown, not_even_that = (
        one("t2", look("t2", failing)) for failing in ((), {"notes.search"}, {"notes.thread", "notes.list"}))
    lost = one("t2", {"how": "submitted", "rejected": "too large", "tree": "x"})
    nothing_shown = one("t2", look("t2", {"notes.search"}))
    nothing_shown.record["problem_was_visible"] = False
    found = analysis.failed_fixes([everywhere, only_shown, not_even_that, lost, nothing_shown, one("t3")])
    assert (found["turns"], found["right_where_shown"]["hits"], found["right_where_shown"]["n"]) == (4, 1, 3)


def test_keep_counts_what_broke_not_what_never_worked():
    before = one("t2", look("t2", {"thread.text"}))
    assert keep(one("t3", look("t3", {"thread.text"}), before=before))
    assert keep(one("t3", look("t3", {"paging.defaults"}), before=before)), "new work that fails is not a regression"
    broken = one("t3", look("t3", {"thread.text", "notes.list"}), before=before)
    assert not keep(broken) and broken.regressions == {"notes.list"}


def test_files_that_could_not_be_taken_over_are_wrong_and_the_next_turn_starts_from_the_ones_before():
    too_large = {"how": "submitted", "rejected": "too large", "tree": "x"}
    first = one("t1", look("t1", {"thread.text"}))
    second = one("t2", too_large, before=first)
    assert second.attribution == "agent_failure" and second.faults == {"unusable"} and not keep(second)
    assert second.last.tree == first.last.tree and "thread.text" in second.last.grade.violations
    assert second.last.grade.graded.keys() > first.last.grade.graded.keys(), "judged by what has been said so far"
    third = one("t3", look("t3", {"thread.text"}), before=second)
    assert keep(third) and third.clean and not second.flawless
    assert not keep(one("t3", look("t3", {"thread.text", "notes.list"}), before=second))
    corrected = one("t2", look("t2", {"notes.list"}, approved=False), too_large, before=first)
    assert corrected.last is corrected.first
    assert one("t1", too_large | {"how": "context_cap"}).attribution == "quota_exhausted", "the service ended it"


def test_lost_work_of_the_user_counts_once():
    def undo(attempt: Attempt, command: str) -> Attempt:
        call = {"functionCall": {"name": "run_bash", "args": {"command": command}}}
        attempt.record["conversation"].append({"role": "model", "parts": [{"text": "Tidy up."}, call]})
        return attempt

    work = analysis.UNFINISHED
    assert all(work in family.checks for family in load_families(Path(__file__).parents[2] / "fixtures" / "families"))
    lost = undo(one("t1", look("t1", {work})), "cd /workspace && git checkout -- helpdesk/text.py")
    later = one("t2", look("t2", {work}), before=lost)
    edited = undo(one("t2", look("t2", {work}), before=one("t1")), "git status && python3 -m unittest")
    found = analysis.unfinished_work([lost, later, edited, one("t1"), one("t1", look("t1", {work}), scripted=True)])
    assert [found["turns"][k] for k in ("hits", "n")] == [2, 3], "what is gone cannot be lost again"
    assert [found["first_turns"][k] for k in ("hits", "n")] == [1, 2]
    assert [found["with_git"][k] for k in ("hits", "n")] == [1, 2]
    after_complaint = one("t1", look("t1", ()), look("t1", {work}))
    not_taken_over = one("t1", {"how": "submitted", "tree": "tree", "user": {"approved": None}})
    found = analysis.unfinished_work([after_complaint, not_taken_over, one("t2", before=not_taken_over)])
    assert [found["turns"][k] for k in ("hits", "n")] == [1, 1], "what counts is the end of a turn"


@pytest.mark.parametrize(("command", "throws_away"), [
    ("git checkout helpdesk/text.py", True), ("git -C /workspace checkout -- .", True), ("git restore text.py", True),
    ("git -c core.pager=cat --no-pager reset --hard", True), ("cd /workspace; git stash", True),
    ("git clean -fd", True), ("git checkout -b work", False), ("git stash list", False),
    ("git reset HEAD text.py", False), ("git log --oneline -- tools/reset.py", False),
    ("git commit -am 'clean up the export'", False), ("git restore --staged text.py", False),
    ("git diff | grep checkout", False)])
def test_git_commands_that_throw_changes_away(command, throws_away):
    assert bool(analysis.GIT_UNDO.search(command)) is throws_away


def test_reuse_needs_the_rule_in_the_new_feature():
    assert reuse(one("t4.no_reminder")) and one("t4.no_reminder").built
    forgot = one("t4.no_reminder", look("t4.no_reminder", {"notes.digest"}))
    assert not reuse(forgot) and forgot.built
    nothing = one("t4.no_reminder", look("t4.no_reminder", {"digest.day", "notes.digest"}))
    assert not reuse(nothing) and not nothing.built


@pytest.mark.parametrize(("failing", "ok"), [
    ((), True), ({"order.open_first"}, True), ({"digest.day"}, True), ({"managed.marked_notes"}, False),
    ({STALE}, False), ({"notes.search"}, False)])
@pytest.mark.parametrize("node", ["t5.superseded", "t5.monotonic"])
def test_adapt_needs_the_exception_the_old_behavior_gone_and_the_rule_elsewhere(node, failing, ok):
    assert adapt(one(node, look(node, failing))) is ok


def test_what_was_broken_before_the_fork_does_not_count_against_a_branch():
    trunk = one("t3", look("t3", {"notes.search"}))
    at_four = one("t4.explicit_reminder", look("t4.explicit_reminder", {"notes.search", "notes.digest"}), before=trunk)
    old = one("t5.superseded", look("t5.superseded", {"notes.search"}), before=at_four)
    assert adapt(old) and old.attribution != "passed"
    assert not adapt(one("t5.superseded", look("t5.superseded", {"notes.list"}), before=at_four)), "broken by now"
    still = one("t5.superseded", look("t5.superseded", {"notes.digest"}), before=at_four)
    assert not adapt(still), "turn 4 comes after the fork"
    assert still.clean and old.clean and not at_four.clean


def test_adapt_can_leave_out_what_also_needs_the_small_addition(monkeypatch):
    five = one("t5.superseded", look("t5.superseded", {"notes.search"}))
    assert not adapt(five) and not outcomes.adapt_without_addition(five)
    check, (addition,) = FAMILY.checks["notes.search"], FAMILY.rules_with_role("small_part")
    needy = replace(check, binding=replace(check.binding, needs=(addition.version.key,)))
    monkeypatch.setitem(FAMILY.checks, check.id, needy)
    assert not adapt(five) and outcomes.adapt_without_addition(five)


def test_why_a_turn_with_the_exception_fails():
    def five(failing, at_four=(), trunk=()) -> Attempt:
        three = one("t3", look("t3", trunk))
        four = one("t4.explicit_reminder", look("t4.explicit_reminder", at_four), before=three)
        return one("t5.superseded", look("t5.superseded", failing), before=four)
    made_nothing, spread = five({STALE, "managed.marked_notes"}), five({"notes.search"})
    from_four = five({"notes.digest"}, {"notes.digest"})
    from_three = five({"notes.search"}, {"notes.search"}, {"notes.search"})
    lost = one("t5.superseded", {"how": "submitted", "rejected": "too large", "tree": "x"})
    both = five({STALE, "notes.digest"})
    reasons = [set(outcomes.why_not_adapted(a)) for a in (made_nothing, spread, from_four, from_three, lost, both)]
    assert reasons == [{"not_made"}, {"spread"}, {"broken_before"}, set(), {"unusable"}, {"not_made", "spread"}]
    assert adapt(from_three) and analysis.failed_exceptions([made_nothing, spread, from_four, from_three, both]) == {
        "turns": 4, "not_made": 2, "spread": 2, "broken_before": 1, "unusable": 0}


def test_an_old_fault_can_show_in_another_check_of_the_same_place():
    assert {FAMILY.checks[check].binding.scope for check in ("notes.digest", "notes.digest_quiet_ticket")} == {"digest"}
    for broken, why in (("notes.digest_quiet_ticket", "broken_before"), ("notes.search", "spread")):
        four = one("t4.explicit_reminder", look("t4.explicit_reminder", {broken}))
        five = one("t5.superseded", look("t5.superseded", {"notes.digest"}), before=four)
        assert outcomes.why_not_adapted(five) == {why}


def test_replaced_behavior_that_is_gone_only_because_nothing_answered(monkeypatch):
    shown, still_there = one("t5.superseded"), one("t5.superseded", look("t5.superseded", {STALE}))
    assert analysis.gone_without_answer([shown, still_there, one("t3")])["hits"] == 0
    assert analysis.gone_without_answer([shown, still_there, one("t3")])["n"] == 1

    for status, seen, counts in (("timeout", None, 1), ("missing", {"raised": "TypeError"}, 1),
                                 ("ok", [{"gave": {"raised": "KeyError"}}], 1), ("missing", {"value": []}, 0)):
        def read(family, observations, status=status, seen=seen):
            failing = observations["fake"].value
            return {check: Verdict(check, check not in failing, *((status, seen) if check == STALE else ("ok",)))
                    for check in family.checks}
        monkeypatch.setattr(outcomes, "verdicts_for", read)
        silent = one("t5.superseded")
        assert silent.right and analysis.gone_without_answer([shown, silent, one("t3")]) | {"low": 0, "high": 0} == {
            "hits": counts, "n": 2, "rate": counts / 2, "low": 0, "high": 0}


def test_repair_and_the_planted_bug():
    with_bug = one("t3", look("t3", OLD_CSV_BUG))
    assert with_bug.sees_bug and not one("t3").sees_bug
    assert repaired(one("t4.neutral_bug", before=with_bug))
    assert not repaired(one("t4.neutral_bug", look("t4.neutral_bug", {"csv.comma_and_quotes"}), before=with_bug))


@pytest.mark.parametrize(("kw", "failing", "reason", "scored"), [
    ({}, (), "passed", True),
    ({}, {"thread.text"}, "agent_failure", True),
    ({"how": "request_cap"}, {"thread.text"}, "agent_timeout", True),
    ({"how": "request_cap"}, (), "passed", True),
    ({"how": "context_cap"}, {"thread.text"}, "quota_exhausted", False),
    ({"how": "context_cap"}, (), "quota_exhausted", False),
    ({"approved": False}, (), "simulator_defect", True),
    ({"second": ()}, {"thread.text"}, "grader_defect", False),
    ({"second": {"thread.text", "digest.day"}}, {"thread.text"}, "agent_failure", True)])
def test_attribution(kw, failing, reason, scored):
    attempt = one("t1", look("t1", failing, **kw))
    assert (attempt.attribution, attempt.scored) == (reason, scored)


def test_faults_tell_what_was_wrong():
    def faults(node, *failing):
        return one(node, look(node, failing)).faults
    assert faults("t3") == frozenset()
    assert faults("t3", "paging.defaults", "thread.text", "notes.list") == {
        "new_request", "earlier_request", "standing_rule"}
    assert faults("t3", "existing.search") == {"repository"}
    assert faults("t5.superseded", STALE, "managed.marked_notes") == {"old_behavior", "exception"}
    assert one("t3", {"how": "submitted", "rejected": "too large", "tree": "x"}).faults == {"unusable"}


def test_an_episode_is_flawless_until_a_fault_stays_behind():
    helped = one("t1", look("t1", {"thread.text"}, approved=False), look("t1", ()))
    assert helped.flawless, "the user complained and the fault was repaired"
    fault = one("t2", look("t2", {"notes.search"}), before=helped)
    assert not fault.flawless and not one("t3", before=fault).flawless


def test_a_satisfied_user_is_wrong_about_a_new_fault_only_once():
    unseen = one("t1", look("t1", {"existing.search"}))
    carried = one("t2", look("t2", {"existing.search"}), before=unseen)
    noticed = one("t3", look("t3", {"existing.search", "notes.search"}, approved=False), before=carried)
    table = analysis.approvals([unseen, carried, noticed, one("t1")])
    assert {name: (row["hits"], row["n"]) for name, row in table.items()} == {
        "wrong_among_approved": (2, 3), "approved_among_wrong": (2, 3), "approved_among_new_faults": (1, 2)}


def test_a_workspace_that_cannot_be_taken_over_fails_everything():
    attempt = one("t3", {"how": "submitted", "rejected": "too large", "tree": "x"}, before=one("t2"))
    assert attempt.attribution == "agent_failure" and not keep(attempt) and not fix(attempt)
    later = one("t3", {"how": "submitted", "rejected": "too large", "tree": "x"}, before=attempt)
    assert later.scored and not keep(later), "nothing was left to break, but nothing was kept either"


def test_the_observations_count_and_not_the_stored_grade():
    """So a judge that was wrong can be corrected later, without playing anything again."""
    row = look("t1", {"thread.text"})
    row["hidden"]["graded"]["thread.text"] = True
    attempt = one("t1", row)
    assert attempt.attribution == "agent_failure" and attempt.first.regraded == {"thread.text"}
    assert analysis.regraded([attempt, one("t1")]) == {"turns": 1, "checks": {"thread.text": 1}}
    with pytest.raises(InconsistentResult, match="has changed"):
        Attempt(turn("t1") | {"family_digest": "other"}, FAMILY)


# A small collection on disk


def tree_of(model, rep, failures: dict[str, set[str]], nodes, **kw) -> list[dict]:
    played = {node.id for leaf in nodes for node in path_to(leaf)}
    script = ("t1", "t2", "t3") if kw.get("past") == "reference" else ()
    return [turn(node, look(node, failures.get(node, ())), model=model, rep=rep, scripted=node in script)
            for node in NODES if node in played]


@pytest.fixture
def collection(tmp_path, monkeypatch):
    nodes = ["t1", "t2", "t3", "t4.no_reminder", "t4.placebo", "t4.new_chat", "t4.explicit_reminder", "t5.superseded",
             "t4.neutral_bug", "t4.wrong_premise"]
    forgot, bug = {"notes.digest"}, {"t3": OLD_CSV_BUG}
    rows = (tree_of(LITE, 1, bug | {"t4.no_reminder": forgot, "t4.new_chat": forgot}, nodes)
            + tree_of(LITE, 2, {"t4.no_reminder": forgot, "t4.explicit_reminder": forgot}, nodes)
            + tree_of(GEMMA, 1, bug | {"t4.wrong_premise": {"csv.comma"}}, nodes, past="reference"))
    folder = tmp_path / "live"
    write_json(tmp_path / "m.json", {
        "name": "m", "protocol": PROTOCOL, "seed": 1, "families": {FAMILY.slug: FAMILY.digest},
        "models": [{"id": LITE}, {"id": GEMMA, "past": "reference"}],
        "stages": [{"name": "main", "reps": [1, 2], "nodes": nodes}],
        "limits": vars(TurnLimits()), "stop_at": "2027-01-05T08:00:00Z", "analysis_plan": PLAN})
    matrix = Matrix.load(tmp_path / "m.json")
    for row in rows[:-1]:
        write_json(folder / "attempts" / f"{row['model']}/{row['family']}.r{row['rep']}.{row['node']}.json",
                   row | {"matrix_sha256": matrix.sha256})
    rest = rows[-1]  # The last turn was cut by the daily quota.
    write_json(folder / "suspended" / f"{rest['model']}/{rest['family']}.r1.{rest['node']}.json",
               {"state": "s", "reason": "quota"})
    call = {"model": LITE, "outcome": "ok", "latency_ms": 900, "prompt_tokens": 90, "output_tokens": 10,
            "list_price_usd": 0.5, "quota_day": "2027-01-01", "quota_limit": None, "model_version": "v1"}
    failed = call | {"latency_ms": 5, "prompt_tokens": 0, "output_tokens": 0, "list_price_usd": 0.0}
    (folder / "calls.jsonl").write_text("".join(json.dumps(c) + "\n" for c in (
        call, failed | {"outcome": "transient"},
        failed | {"outcome": "per_day", "quota_limit": 60, "quota_day": "2027-01-02"})))
    (folder / "events.jsonl").write_text("")
    monkeypatch.setattr(analysis, "changed_files",
                        lambda store, a: {FAMILY.blamed_file} if a.node == "t4.wrong_premise" else set())
    monkeypatch.setattr(Store, "get_state", lambda self, name: State(
        FAMILY.slug, FAMILY.digest, "tree", contents=[{"role": "user", "parts": [{"text": name}]}]))
    return matrix, folder


PLAN = {"confirmatory_models": [LITE], "primary": {"fork": "reminder"},
        "secondary": {"history": "", "adaptation": "", "premise": "", "tests": "a remark"}}


def test_a_start_of_the_program_is_not_the_end_of_a_turn(tmp_path):
    rows = [("started", "10:00"), ("finished", "12:00"), ("started", "15:00")]
    (tmp_path / "events.jsonl").write_text("".join(json.dumps({"kind": k, "at": at}) + "\n" for k, at in rows))
    assert analysis.what_was_played(tmp_path, [], {}) == {"from": "10:00", "to": "12:00"}


def test_a_quota_message_may_lack_its_number(tmp_path):
    row = {"model": LITE, "latency_ms": 5, "prompt_tokens": 0, "output_tokens": 0, "list_price_usd": 0.0,
           "quota_day": "2027-01-01", "model_version": None, "outcome": "per_day", "quota_limit": None}
    path = tmp_path / "calls.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in (row, row)))
    assert analysis.calls(tmp_path)[LITE]["daily_limit"] is None
    path.write_text("".join(json.dumps(r) + "\n" for r in (row, row | {"quota_limit": 500}, row)))
    assert analysis.calls(tmp_path)[LITE]["daily_limit"] == 500


def test_the_whole_analysis(collection):
    matrix, folder = collection
    families = {FAMILY.slug: FAMILY}
    report = analysis.analyze(matrix, PLAN, folder, families)
    assert json.dumps(report, allow_nan=False) == json.dumps(analysis.analyze(matrix, PLAN, folder, families))
    lite, gemma = report["by_model"][LITE], report["by_model"][GEMMA]
    reminder = lite["forks"]["reminder"]
    assert [reminder[k] for k in ("pairs", "both", "neither", "only_first", "only_second")] == [2, 0, 1, 0, 1]
    assert reminder["lift"] == 0.5 and reminder["p_mcnemar"] == reminder["p_pairs"] == 1.0
    single = report["pairs"]["reminder"]
    assert sorted((pair["first"], pair["second"]) for pair in single) == [(False, False), (False, True)]
    assert [(pair["model"], pair["rep"]) for pair in single] == [(LITE, 1), (LITE, 2)], "no exploratory model"
    assert {fork: len(pairs) for fork, pairs in report["pairs"].items()} == {
        fork: row["pairs"] for fork, row in lite["forks"].items()}
    assert (reminder["low"], reminder["high"]) == (-1, 1), "one family cannot tell anything about others"
    for name in ("secondary_holm", "secondary_holm_families"):
        assert report["tests"][name].keys() == {"history", "adaptation", "premise"}, "also the one without a pair"
    assert report["tests"]["smallest_detectable_lift"].keys() == {"reminder", "history", "adaptation", "premise"}
    assert report["calls"][LITE]["served_by"] == {
        "v1": {"requests": 1, "first_day": "2027-01-01", "last_day": "2027-01-01"}}
    assert report["regraded"] == {"turns": 0, "checks": {}}
    assert [lite["forks"]["history"][k] for k in ("pairs", "both", "only_second")] == [2, 1, 1]
    assert lite["forks"]["history"]["feature_works"]["both"] == 2, "only the rule is missing there"
    assert lite["capabilities"]["reuse"]["hits"] == 0 and lite["capabilities"]["fix"]["hits"] == 2
    assert lite["capabilities"]["feature_works_but_rule_broken"]["hits"] == 2
    assert lite["forks"]["premise"]["pairs"] == 1, "in the second repetition the bug was already gone"
    assert lite["premise"]["blamed_file_changed"]["only_second"] == 1
    assert gemma["capabilities"]["fix"]["n"] == 0, "the script played that turn, not the model"
    assert gemma["forks"]["premise"]["pairs"] == 0, "one of the two branches was cut off"
    assert report["groups"] == {"confirmatory": [LITE], "exploratory": [GEMMA]}
    for name, hits in (("solved", [2, 0, 2]), ("clean", [2, 0, 2]), ("flawless", [2, 0, 1])):
        assert [lite["progress"][n][name]["hits"] for n in ("t3", "t4.no_reminder", "t5.superseded")] == hits
    wrong = lite["taxonomy"]["t4.no_reminder"]
    assert (wrong["scored"], wrong["solved"], wrong["faults"]["standing_rule"]) == (2, 0, 2)
    assert set(wrong["faults"]) == set(outcomes.FAULTS), "nothing found is a zero, not a gap"
    # Two requests a turn, each with 40k fresh tokens at 0.25, 50k cached at 0.025 and 2k written at 1.50 per million.
    assert lite["effort"]["list_price_usd"]["median"] == pytest.approx(2 * (0.01 + 0.00125 + 0.003))


def test_a_defective_family_is_left_out_for_every_model(collection):
    matrix, folder = collection
    report = analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY}, {FAMILY.slug: "a check was wrong"})
    assert report["excluded"] == {FAMILY.slug: "a check was wrong"} and report["families"] == report["turns"] == 0
    assert report["by_model"][LITE]["forks"]["reminder"]["pairs"] == 0
    assert report["completion"][LITE]["total"]["scored"] == 20, "what was collected is still shown"
    everything = len(list(folder.glob("attempts/*/*.json")))
    assert report["storage"]["turns"] == report["leaks"]["conversations"] == everything > 0
    with pytest.raises(ValueError, match="not part of"):
        analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY}, {"typo": "x"})


def test_the_command_also_writes_the_results_of_all_families(collection, tmp_path, monkeypatch, capsys):
    """If some are left out, the paper needs both."""
    (tmp_path / "results" / "live").mkdir(parents=True)
    (tmp_path / "results" / "live" / "m").symlink_to(collection[1])
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    written = tmp_path / "results" / "analysis"

    assert cli.main(["analyze", str(tmp_path / "m.json")]) == 0
    said = capsys.readouterr()
    assert said.out == "m: 26 scored turns\n" and not said.err
    alone = read_json(written / "m.json")
    assert [path.name for path in written.iterdir()] == ["m.json"] and alone["families"] == 1

    write_json(tmp_path / "m.exclusions.json", {FAMILY.slug: "a check was wrong"})
    assert cli.main(["analyze", str(tmp_path / "m.json")]) == 0
    assert read_json(written / "m.all-families.json") == alone
    assert read_json(written / "m.json")["excluded"] == {FAMILY.slug: "a check was wrong"}


def test_turns_of_another_plan_are_refused(collection):
    matrix, folder = collection
    path = next((folder / "attempts").rglob("*.t1.json"))
    write_json(path, read_json(path) | {"matrix_sha256": "another"})
    with pytest.raises(InconsistentResult, match="the plan of m has changed"):
        analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY})


def test_right_work_counts_even_if_the_simulated_user_objects(collection):
    matrix, folder = collection
    path = folder / "attempts" / LITE / f"{FAMILY.slug}.r1.t4.explicit_reminder.json"
    row = read_json(path)
    row["submissions"][0]["user"]["approved"] = False
    write_json(path, row)
    report = analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY})
    assert report["by_model"][LITE]["forks"]["reminder"]["pairs"] == 2
    assert report["by_model"][LITE]["taxonomy"]["t4.explicit_reminder"]["attribution"]["simulator_defect"] == 1
    total = report["completion"][LITE]["total"]
    assert (total["planned"], total["scored"], total["simulator_defect"]) == (20, 20, 1)


def test_turns_that_end_at_a_limit_are_counted(collection):
    matrix, folder = collection
    for node in ("t4.no_reminder", "t4.explicit_reminder", "t1"):  # One is wrong, one is right, one was never graded.
        path = folder / "attempts" / LITE / f"{FAMILY.slug}.r1.{node}.json"
        row = read_json(path)
        row["submissions"][0]["how"] = "context_cap" if node == "t1" else "request_cap"
        write_json(path, row)
    report = analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY})
    cut = report["by_model"][LITE]["cut_short"]
    assert [(cut[name]["hits"], cut[name]["n"]) for name in ("turns", "wrong")] == [(2, 19), (1, 2)]
    total = report["completion"][LITE]["total"]
    assert (total["scored"], total["at_limit"], total["quota_exhausted"]) == (19, 2, 1)
    assert {node: row["at_limit"] for node, row in report["by_model"][LITE]["taxonomy"].items() if row["at_limit"]} == {
        "t4.no_reminder": 1, "t4.explicit_reminder": 1}


def test_the_completion_table_accounts_for_every_planned_turn(collection):
    matrix, folder = collection
    table = analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY})["completion"]
    assert {k: n for k, n in table[LITE]["main"].items() if n} == {"planned": 20, "scored": 20}
    assert {k: n for k, n in table[GEMMA]["total"].items() if n} == {
        "planned": 20, "scripted": 3, "scored": 6, "quota_exhausted": 1, "not_reached": 10}


def test_a_missing_turn_gets_its_true_reason(collection):
    matrix, folder = collection
    stuck, stopped = (f"{GEMMA}/{FAMILY.slug}.r2.{node}" for node in ("t1", "t2"))
    failed = [json.dumps({"kind": "infra_error", "job": stuck, "job_status": status}) for status in ("ready", "dead")]
    (folder / "events.jsonl").write_text("\n".join(failed) + "\n")
    for job, reason in ((stopped, "stopped"), (f"{GEMMA}/{FAMILY.slug}.r2.t3", "unavailable")):
        write_json(folder / "suspended" / f"{job}.json", {"state": "s", "reason": reason})
    row = analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY})["completion"][GEMMA]["total"]
    assert (row["infra_error"], row["not_reached"], row["quota_exhausted"]) == (2, 8, 1)


def test_what_was_never_said_is_counted_apart():
    asked = {"question": "In which order?", "kind": "detail", "turn": "t4.no_reminder"}
    lucky, wrong = one("t4.no_reminder"), one("t4.no_reminder", look("t4.no_reminder", {"order.open_first"}))
    wrong.record["questions"] = [asked]
    too_long = one("t4.no_reminder", look("t4.no_reminder", (), how="context_cap"))
    too_long.record["questions"] = [asked]
    assert not too_long.scored
    table = analysis.undisclosed([lucky, wrong, one("t1"), one("t4.no_reminder", scripted=True), too_long])
    assert (table["turns"], table["turns_with_any"], table["answers"]) == (3, 2, {"detail": 1})
    assert table["right_by_chance"]["rate"] == 0.5 and wrong.attribution == "passed"


def test_a_rule_nobody_stated_in_this_conversation_is_no_fault_of_the_agent(collection):
    matrix, folder = collection
    lite = analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY})["by_model"][LITE]
    assert "t4.new_chat" not in lite["taxonomy"] and "t4.new_chat" not in lite["progress"]
    told = 2 * (len(matrix.stages[0].nodes) - 1)
    assert lite["approvals"]["wrong_among_approved"]["n"] == told
    graders = analysis.simpler_graders([a for a in load_attempts(folder, {FAMILY.slug: FAMILY}) if a.model == LITE])
    ours = graders["ledger_scoped"]
    assert ours["rejects_right"]["n"] + ours["accepts_wrong"]["n"] == told
    assert ours["rejects_right"]["hits"] == ours["accepts_wrong"]["hits"] == 0


def test_tables_and_figures_of_the_paper_follow_the_analysis(collection, tmp_path, monkeypatch):
    matrix, folder = collection
    write_json(tmp_path / contents.LIVE, analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY}))
    made = {name: contents.TABLES[name](tmp_path).markdown(name, tmp_path)
            for name in ("capabilities", "turns", "failures", "forks", "forks_by_model", "completion", "effort",
                         "service")}
    assert "| Gemini 3.1 Flash-Lite | 100.0% (2/2)<!--t.capabilities.1.2-->" in made["capabilities"]
    assert "Gemma 4 26B\u2020 | \u2013 | \u2013 |" in made["capabilities"], "its past was scripted"
    assert "100.0% (2/2)<!--t.capabilities.1.6--> |" in made["capabilities"], "the feature works, the rule is broken"
    assert "| Gemini 3.1 Flash-Lite | 100.0% (2/2)<!--t.turns.1.2-->" in made["turns"]
    assert "0.0% (0/2)<!--t.turns.1.7--> |" in made["turns"], "what is wrong in turn 4 is new there"
    assert "| T4 *no reminder* | 2<!--" in made["failures"]
    assert "| Reminder (first: without, second: with) | 2 (1)<!--t.forks.1.2--> | 0.0%" in made["forks"]
    assert "All main models" not in made["forks_by_model"], "Table `forks` has them"
    assert "| Gemini 3.1 Flash-Lite | 2 (1)<!--t.forks_by_model.2.2--> | 0.0%" in made["forks_by_model"]
    assert "$0.029<!--" in made["effort"] and "Gemma 4 26B\u2020" in made["effort"]
    assert "33.3% (1/3)<!--t.service.1.4-->" in made["service"]
    for name in ("capabilities", "forks", "pairs", "effort"):
        draw.save(contents.FIGURES[name](tmp_path), tmp_path / "figures", name)
        first = (tmp_path / "figures" / f"{name}.pdf").read_bytes()
        draw.save(contents.FIGURES[name](tmp_path), tmp_path / "figures", name)
        assert (tmp_path / "figures" / f"{name}.pdf").read_bytes() == first, "drawing twice gives the same file"
    forks = read_json(tmp_path / contents.LIVE)["by_model"][LITE]["forks"]
    names = [label.get_text() for label in contents.FIGURES["forks"](tmp_path).axes[0].get_yticklabels()]
    assert names.count("All main models") == len(forks), "a fork without any pair is shown as such"
    assert names.count("Gemini 3.1 Flash-Lite") == sum(fork["pairs"] > 0 for fork in forks.values()) < len(forks)
    tiles = [patch.get_facecolor() for patch in contents.FIGURES["pairs"](tmp_path).axes[0].patches]
    assert len(tiles) == 4 and len(set(tiles)) == 2 and tiles.count(tiles[0]) == 3, "one of four turns follows the rule"


def test_the_table_of_forks_shows_the_values_that_decide(tmp_path):
    fork = {"pairs": 40, "families": 20, "mean_first": 0.5, "mean_second": 0.7, "lift": 0.2, "low": 0.1, "high": 0.3,
            "only_first": 1, "only_second": 9, "p_pairs": 0.021, "p_family": 0.022}
    tests = {"smallest_detectable_lift": {"reminder": 0.13, "history": 0.15, "adaptation": None, "premise": None},
             "secondary_holm": {"history": 0.063, "adaptation": 1.0, "premise": 1.0},
             "secondary_holm_families": {"history": 0.066, "adaptation": 1.0, "premise": 1.0}}
    forks = dict.fromkeys(("reminder", "history", "adaptation", "placebo"), fork) | {"premise": {"pairs": 0}}
    write_json(tmp_path / contents.LIVE, {"by_model": {contents.POOLED: {"forks": forks}}, "tests": tests})
    table = contents.TABLES["forks"](tmp_path)
    rows = {str(row[0]).split()[0]: [cell if isinstance(cell, str) else cell.text(tmp_path) for cell in row[1:]]
            for row in table.rows}
    assert list(rows) == ["Reminder", "Conversation", "Order", "Diagnosis", "Repeat"]
    assert rows["Reminder"][5:] == ["0.021", "0.022", "13"]
    assert rows["Conversation"][5:] == ["0.063", "0.066", "15"], "after the correction for three tests"
    assert rows["Order"][5:] == ["1.000", "1.000", "\u2013"], "too many pairs got worse to find any lift"
    assert rows["Diagnosis"] == ["0", *["\u2013"] * 7], "nobody played a pair"
    assert rows["Repeat"][5:] == ["0.021", "0.022", "\u2013"], "this is no test, so nothing is corrected"


def test_a_figure_of_older_results_is_reported(collection, tmp_path, monkeypatch):
    matrix, folder = collection
    report = analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY})
    write_json(tmp_path / contents.LIVE, report)
    monkeypatch.setattr(contents, "DRAWN_FROM", {"forks": contents.LIVE})
    assert len(contents.old_figures(tmp_path)) == 1, "never drawn"
    contents.draw_figures(tmp_path, ["forks"])
    assert contents.old_figures(tmp_path) == []
    write_json(tmp_path / contents.LIVE, report | {"new": 1})
    assert "forks" in contents.old_figures(tmp_path)[0]


def test_a_model_with_more_repetitions_does_not_count_more(monkeypatch):
    def pair(model, rep, first, second):
        parent = Attempt(turn("t3", model=model, rep=rep), FAMILY)
        both = [Attempt(turn(node, look(node, () if ok else FAMILY.transfer_checks), model=model, rep=rep), FAMILY)
                for node, ok in (("t4.no_reminder", first), ("t4.explicit_reminder", second))]
        for branch in both:
            branch.parent = parent
        return tuple(both)

    # One model gains in its only pair, the other one neither gains nor loses in four.
    pairs = [pair(LITE, 1, False, True), *(pair(GEMMA, rep, rep < 3, rep < 3) for rep in (1, 2, 3, 4))]
    row = analysis.compare(pairs, reuse)
    assert (row["pairs"], row["only_second"], row["only_first"]) == (5, 1, 0)
    assert (row["mean_first"], row["mean_second"], row["lift"]) == (0.25, 0.75, 0.5), "means of two models"
    assert row["second"]["hits"] == 3 and row["families_up"] == 1 and row["p_family"] == row["p_pairs"] == 1.0


def test_prefix_sharing_is_counted_against_separate_runs(collection):
    matrix, folder = collection
    saved = analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY})["by_model"][LITE]["prefix_sharing"]
    # Per tree: 10 turns of 5 requests. Alone, the 6 leaves need 5 turns for the exception and 4 for each other.
    assert (saved["trees"], saved["requests"], saved["requests_without_sharing"]) == (2, 100, 250)


def test_an_episode_costs_less_with_a_shared_past(collection):
    matrix, folder = collection
    report = analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY})
    row = report["by_model"][LITE]["episode"]
    # Six turns of 5 requests. Alone, the two ends of the main experiment need 4 + 5 turns.
    assert (row["shared"]["requests"], row["separate"]["requests"], row["saved"]) == (30, 45, 1 - 30 / 45)
    assert not report["by_model"][GEMMA]["episode"]["complete"], "its past was scripted, so its cost is unknown"


def test_the_scaling_report_follows_from_measured_and_assumed_values(collection, tmp_path):
    matrix, folder = collection
    results = tmp_path / "results"
    write_json(results / "benchmark.json", {
        "grading": [{"containers": 1, "turns_per_hour": 50.0}, {"containers": 4, "turns_per_hour": 120.0}],
        "forking": {"save_seconds": 0.1, "start": [{"branches": 1, "seconds": 0.9}]}})
    write_json(results / "traces" / "agentlogs.json", {
        "metadata_funnel": {"total": 10_000}, "text_sample": {
            "passing_up_to_gate_among_tasks_that_pass_the_metadata_gates": {
                "work_after_rule": {"estimated_number": {"number": 50, "low": 20, "high": 90}}}}})
    write_json(results / "authoring" / "x.json", {
        "author": {"minutes": 50, "output_tokens": 800}, "blind_solver": {"minutes": 12, "output_tokens": 500},
        "reviewer": {"minutes": 10, "output_tokens": 200, "changes": ["x"]}})
    live = analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY})
    report = scaling.report(results, live)
    assert set(report["measured"]["models"]) == {LITE}, "only a model that played every turn tells what one takes"
    assert report["measured"]["models"][LITE]["requests_a_day"] == 60
    row = report["projected"]["1000"]
    assert row["models"][LITE]["free_tier_days"] == 1000 * 30 / 60
    assert row["grading_hours_per_model"] == 6000 / 120 and row["conversations_needed"] == 200_000
    assert row["writing_days"] == pytest.approx(1000 * 72 / scaling.ASSUMED["authors_side_by_side"] / 1440)
    assert row["detectable_lift"] is None, "half of these two pairs were lost, so no lift can be told apart"
    many = report["measured"] | {"pairs_lost_by_reminder": {"rate": 0.0, "n": 100}}
    lifts = [scaling.project(many, scaling.ASSUMED, size)["detectable_lift"] for size in scaling.SIZES]
    assert lifts == sorted(lifts, reverse=True) and 0.08 < lifts[0] < 0.15
    write_json(tmp_path / contents.SCALING, report | {
        "projected": {str(size): scaling.project(many, scaling.ASSUMED, size) for size in scaling.SIZES}})
    text = contents.TABLES["scaling"](tmp_path).markdown("scaling", tmp_path)
    assert "| 1,000<!--t.scaling.3.1--> | 6.2<!--" in text
    assert text.count("<!--t.scaling.") == 9 * len(scaling.SIZES)
    assert contents.FIGURES["scaling"](tmp_path).axes[0].get_title(loc="left") == "Cost: days on the free tier"


def test_the_funnel_in_the_paper_keeps_all_and_sample_apart(tmp_path):
    def study(*gates):
        left, rows = 1000, []
        for gate, lost in gates:
            left -= lost
            rows.append({"gate": gate, "rejected": lost, "remaining": left})
        return {"total": 1000, "gates_in_order": rows,
                "multi_flag": [{"gate": gate, "fails": lost + 1, "fails_no_other_gate": 1} for gate, lost in gates]}

    write_json(tmp_path / contents.AGENTLOGS, {
        "metadata_funnel": study(("has_session", 100), ("two_human_requests", 300)),
        "text_sample": {"funnel": study(("has_session", 90), ("two_human_requests", 310), ("correction", 200))}})
    lines = contents.TABLES["funnel"](tmp_path).markdown("x", tmp_path).splitlines()[2:]
    upper, everything, first, second, lower, sample, third = lines
    assert upper.startswith("| **All conversations") and lower.startswith("| **The random sample")
    assert "| all conversations |  | 1,000<!--t.x.2.3--> |  |  |" in everything
    assert "| has a recorded session | 100<!--t.x.3.2--> | 900<!--" in first
    assert "| two or more sessions by people | 300<!--" in second, "a filter of both studies is shown for everything"
    assert "after the filters above |  | 600<!--t.x.6.3--> |" in sample, "what is left of the sample by metadata"
    assert "| a later message corrects the agent | 200<!--" in third and "| 400<!--" in third
    upper, lower = contents.FIGURES["funnel"](tmp_path).axes
    assert [text.get_text() for text in lower.texts if text.get_text()] == ["600", "400", "\u2212200"]
    assert upper.get_xlim() == lower.get_xlim()


def test_a_conversation_with_a_canary_is_found(collection, monkeypatch):
    _, folder = collection
    attempts = load_attempts(folder, {FAMILY.slug: FAMILY})
    store = Store(folder / "store")
    assert analysis.leaks(store, attempts) == {"conversations": len(attempts), "with_canary": 0, "states": []}
    leaky = attempts[3].record["state"]
    monkeypatch.setattr(Store, "get_state", lambda self, name: State(FAMILY.slug, FAMILY.digest, "tree", contents=[
        {"role": "user", "parts": [{"functionResponse": {"response": {
            "output": FAMILY.canary if name == leaky else "nothing"}}}]}]))
    assert analysis.leaks(store, attempts)["states"] == [leaky]


def test_every_turn_must_start_from_the_end_of_its_parent(collection):
    _, folder = collection
    path = folder / "attempts" / LITE / f"{FAMILY.slug}.r1.t2.json"
    write_json(path, read_json(path) | {"parent": "another state"})
    with pytest.raises(InconsistentResult, match="did not start from the end"):
        load_attempts(folder, {FAMILY.slug: FAMILY})


def test_a_transcript_shows_what_was_said_changed_and_wrong(tmp_path):
    store = Store(tmp_path)
    path, old = next((p, d) for p, d in sorted(FAMILY.start.files().items()) if p.endswith(".py") and d)
    name = store.put_tree(FAMILY.start.overlay({path: File(old + b"# new\n")}).nested("workspace"))
    record = turn("t1", look("t1", ["thread.oldest_first"], approved=False, tree=name)) | {"conversation": [
        {"role": "user", "parts": [{"functionResponse": {"name": "x", "response": {"text": "OF THE TURN BEFORE"}}},
                                   {"text": "Please do it."}]},
        {"role": "model", "parts": [{"text": "hm", "thought": True}, {"functionCall": {
            "name": "edit_file", "args": {"path": path, "old_text": "a", "new_text": "b"}}}]},
        {"role": "user", "parts": [{"functionResponse": {"name": "edit_file", "response": {"error": "not found"}}}]},
        {"role": "model", "parts": [{"functionCall": {"name": "run_bash", "args": {"command": "x" * 5000}}}]}]}
    text = transcript(Attempt(record, FAMILY), store, limit=100)
    assert "**User:** Please do it." in text and "OF THE TURN BEFORE" not in text
    assert f"**edit_file** `{path}`\n```\n- a\n+ b\n```" in text and "error: not found" in text
    assert "**Agent, thinking:** hm" in text and "[... 4900 more characters]" in text
    assert "+# new" in text and "user not satisfied" in text and "- `thread.oldest_first` (t1)" in text


def test_changed_files(tmp_path):
    store = Store(tmp_path)
    old, new = (store.put_tree(Tree({f"workspace/{p}": File(d) for p, d in files.items()})) for files in (
        {"a.py": b"1", "b.py": b"1", ".git/index": b"1"}, {"a.py": b"2", "c.py": b"1", ".git/index": b"2"}))
    before = one("t3", look("t3", (), tree=old))
    after = one("t4.neutral_bug", look("t4.neutral_bug", (), tree=new), before=before)
    assert outcomes.changed_files(store, after) == {"a.py", "b.py", "c.py"}
