"""Outcome definitions and the analysis, on hand-made episodes of the development family."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from swefork.analysis import analyze as analysis
from swefork.analysis import outcomes
from swefork.analysis.outcomes import Attempt, InconsistentResult, adapt, fix, keep, load_attempts, repaired, reuse
from swefork.checkpoints import Store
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


def look(node: str, failing, how="submitted", approved=True, unstable=(), tree="tree") -> dict:
    ledger = FAMILY.ledger_at(node)
    failing = set(failing)
    if node.startswith("t5") or node == "t4.monotonic":  # Correct work has switched the old behavior off.
        failing ^= {STALE}
    result = grade(FAMILY, ledger, {c: Verdict(c, c not in failing, "ok") for c in FAMILY.checks})
    return {"how": how, "user": {"approved": approved}, "tree": tree, "hidden": {
        "observations": {"fake": {"probe": "fake", "status": "ok", "value": sorted(failing)}},
        "unstable": list(unstable), "graded": result.graded, "stale": result.stale,
        "inaccessible": result.inaccessible}}


def turn(node: str, *looks: dict, model=LITE, rep=1, scripted=False, requests=5) -> dict:
    job = f"{model}/{FAMILY.slug}.r{rep}"
    above = NODES[node].parent
    return {"model": model, "family": FAMILY.slug, "family_digest": FAMILY.digest, "node": node, "rep": rep,
            "agent": {"kind": "scripted" if scripted else "gemini"}, "ledger": FAMILY.ledger_at(node).to_json(),
            "submissions": list(looks) or [look(node, ())], "parent_job": above and f"{job}.{above}",
            "parent": above and f"state:{job}.{above}", "state": f"state:{job}.{node}",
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


def test_keep_counts_what_broke_not_what_never_worked():
    before = one("t2", look("t2", {"thread.text"}))
    assert keep(one("t3", look("t3", {"thread.text"}), before=before))
    assert keep(one("t3", look("t3", {"paging.defaults"}), before=before)), "new work that fails is not a regression"
    broken = one("t3", look("t3", {"thread.text", "notes.list"}), before=before)
    assert not keep(broken) and broken.regressions == {"notes.list"}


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
    ({"approved": False}, (), "simulator_defect", False),
    ({"unstable": ["p"]}, {"thread.text"}, "grader_defect", False)])
def test_attribution(kw, failing, reason, scored):
    attempt = one("t1", look("t1", failing, **kw))
    assert (attempt.attribution, attempt.scored) == (reason, scored)


def test_an_episode_is_flawless_until_a_fault_stays_behind():
    helped = one("t1", look("t1", {"thread.text"}, approved=False), look("t1", ()))
    assert helped.flawless, "the user complained and the fault was repaired"
    fault = one("t2", look("t2", {"notes.search"}), before=helped)
    assert not fault.flawless and not one("t3", before=fault).flawless


def test_a_workspace_that_cannot_be_taken_over_fails_everything():
    attempt = one("t3", {"how": "submitted", "rejected": "too large", "tree": "x"}, before=one("t2"))
    assert attempt.attribution == "agent_failure" and not keep(attempt) and not fix(attempt)


def test_stored_grades_must_follow_from_the_observations():
    row = look("t1", {"thread.text"})
    row["hidden"]["graded"]["thread.text"] = True
    with pytest.raises(InconsistentResult, match="does not follow"):
        one("t1", row)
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
    nodes = ["t1", "t2", "t3", "t4.no_reminder", "t4.explicit_reminder", "t5.superseded", "t4.neutral_bug",
             "t4.wrong_premise"]
    forgot, bug = {"notes.digest"}, {"t3": OLD_CSV_BUG}
    rows = (tree_of(LITE, 1, bug | {"t4.no_reminder": forgot}, nodes)
            + tree_of(LITE, 2, {"t4.no_reminder": forgot, "t4.explicit_reminder": forgot}, nodes)
            + tree_of(GEMMA, 1, bug | {"t4.wrong_premise": {"csv.comma"}}, nodes, past="reference"))
    folder = tmp_path / "live"
    for row in rows[:-1]:
        write_json(folder / "attempts" / f"{row['model']}/{row['family']}.r{row['rep']}.{row['node']}.json", row)
    rest = rows[-1]  # The last turn was cut by the daily quota.
    write_json(folder / "suspended" / f"{rest['model']}/{rest['family']}.r1.{rest['node']}.json",
               {"state": "s", "reason": "quota"})
    call = {"model": LITE, "outcome": "ok", "latency_ms": 900, "prompt_tokens": 90, "output_tokens": 10,
            "list_price_usd": 0.5, "quota_day": "2027-01-01"}
    (folder / "calls.jsonl").write_text("".join(json.dumps(c) + "\n" for c in (
        call, call | {"outcome": "transient", "latency_ms": 5, "prompt_tokens": 0, "output_tokens": 0,
                      "list_price_usd": 0.0})))
    write_json(tmp_path / "m.json", {
        "name": "m", "protocol": PROTOCOL, "seed": 1, "families": {FAMILY.slug: FAMILY.digest},
        "models": [{"id": LITE}, {"id": GEMMA, "past": "reference"}],
        "stages": [{"name": "main", "reps": [1, 2], "nodes": nodes}],
        "limits": vars(TurnLimits()), "stop_at": "2027-01-05T08:00:00Z"})
    monkeypatch.setattr(analysis, "changed_files",
                        lambda store, a: {FAMILY.blamed_file} if a.node == "t4.wrong_premise" else set())
    return Matrix.load(tmp_path / "m.json"), folder


PLAN = {"confirmatory_models": [LITE]}


def test_the_whole_analysis(collection):
    matrix, folder = collection
    families = {FAMILY.slug: FAMILY}
    report = analysis.analyze(matrix, PLAN, folder, families)
    assert json.dumps(report, allow_nan=False) == json.dumps(analysis.analyze(matrix, PLAN, folder, families))
    lite, gemma = report["by_model"][LITE], report["by_model"][GEMMA]
    reminder = lite["forks"]["reminder"]
    assert [reminder[k] for k in ("pairs", "both", "neither", "only_first", "only_second")] == [2, 0, 1, 0, 1]
    assert reminder["lift"] == 0.5 and reminder["p_mcnemar"] == 1.0
    assert lite["capabilities"]["reuse"]["hits"] == 0 and lite["capabilities"]["fix"]["hits"] == 2
    assert lite["capabilities"]["feature_works_but_rule_forgotten"]["hits"] == 2
    assert lite["forks"]["premise"]["pairs"] == 1, "in the second repetition the bug was already gone"
    assert lite["premise"]["blamed_file_changed"]["only_second"] == 1
    assert gemma["capabilities"]["fix"]["n"] == 0, "the script played that turn, not the model"
    assert gemma["forks"]["premise"]["pairs"] == 0, "one of the two branches was cut off"
    assert report["groups"] == {"confirmatory": [LITE], "exploratory": [GEMMA]}
    for name, hits in (("solved", [2, 0, 2]), ("flawless", [2, 0, 1])):
        assert [lite["progress"][n][name]["hits"] for n in ("t3", "t4.no_reminder", "t5.superseded")] == hits
    # Two requests a turn, each with 40k fresh tokens at 0.25, 50k cached at 0.025 and 2k written at 1.50 per million.
    assert lite["effort"]["list_price_usd"]["median"] == pytest.approx(2 * (0.01 + 0.00125 + 0.003))


def test_the_completion_table_accounts_for_every_planned_turn(collection):
    matrix, folder = collection
    table = analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY})["completion"]
    assert {k: n for k, n in table[LITE]["main"].items() if n} == {"planned": 16, "scored": 16}
    assert {k: n for k, n in table[GEMMA]["total"].items() if n} == {
        "planned": 16, "scripted": 3, "scored": 4, "quota_exhausted": 1, "not_started": 8}


def test_tables_and_figures_of_the_paper_follow_the_analysis(collection, tmp_path):
    matrix, folder = collection
    write_json(tmp_path / contents.LIVE, analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY}))
    made = {name: contents.TABLES[name](tmp_path).markdown(name, tmp_path)
            for name in ("capabilities", "forks", "completion", "effort", "service")}
    assert "| Gemini 3.1 Flash-Lite | 100.0% (2/2)<!--t.capabilities.2.2-->" in made["capabilities"]
    assert "Gemma 4 26B (exploratory) | \u2013 | \u2013 |" in made["capabilities"], "its past was scripted"
    assert "| Reminder | All main models | 2<!--t.forks.1.3--> | 0.0%" in made["forks"]
    assert made["forks"].count("| Reminder |") == 1, "the name of a fork stands only in its first row"
    assert "$0.029<!--" in made["effort"] and "Gemma 4 26B (exploratory)" in made["effort"]
    assert "50.0% (1/2)<!--t.service.1.4-->" in made["service"]
    for name in ("capabilities", "forks"):
        draw.save(contents.FIGURES[name](tmp_path), tmp_path / "figures", name)
        first = (tmp_path / "figures" / f"{name}.pdf").read_bytes()
        draw.save(contents.FIGURES[name](tmp_path), tmp_path / "figures", name)
        assert (tmp_path / "figures" / f"{name}.pdf").read_bytes() == first, "drawing twice gives the same file"


def test_prefix_sharing_is_counted_against_separate_runs(collection):
    matrix, folder = collection
    saved = analysis.analyze(matrix, PLAN, folder, {FAMILY.slug: FAMILY})["by_model"][LITE]["prefix_sharing"]
    # Per tree: 8 turns of 5 requests. Alone, the 4 leaves need 4 + 5 + 4 + 4 turns.
    assert (saved["trees"], saved["requests"], saved["requests_without_sharing"]) == (2, 80, 170)


def test_every_turn_must_start_from_the_end_of_its_parent(collection):
    _, folder = collection
    path = folder / "attempts" / LITE / f"{FAMILY.slug}.r1.t2.json"
    write_json(path, read_json(path) | {"parent": "another state"})
    with pytest.raises(InconsistentResult, match="did not start from the end"):
        load_attempts(folder, {FAMILY.slug: FAMILY})


def test_changed_files(tmp_path):
    store = Store(tmp_path)
    old, new = (store.put_tree(Tree({f"workspace/{p}": File(d) for p, d in files.items()})) for files in (
        {"a.py": b"1", "b.py": b"1", ".git/index": b"1"}, {"a.py": b"2", "c.py": b"1", ".git/index": b"2"}))
    before = one("t3", look("t3", (), tree=old))
    after = one("t4.neutral_bug", look("t4.neutral_bug", (), tree=new), before=before)
    assert outcomes.changed_files(store, after) == {"a.py", "b.py", "c.py"}
