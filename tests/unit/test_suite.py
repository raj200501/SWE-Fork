"""Summaries of the suite count only reports that belong to the families as they are now."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from swefork.analysis.suite import (
    OutdatedReport,
    _with_code,
    describe_suite,
    summarize_blind_solves,
    summarize_controls,
    summarize_mutation_tests,
)
from swefork.families import load_families
from swefork.grading import GRADERS
from swefork.paper import contents
from swefork.policies import GOLD, policies_for
from swefork.trajectory import FORKS, NODES
from swefork.util.jsonio import read_json, write_json
from swefork.validate import VERSION

ROOT = Path(__file__).parents[2]
FAMILY, = load_families(ROOT / "fixtures" / "families", ["helpdesk_portal"])


EVERYONE = frozenset(GRADERS)
ODD = {  # Turns of scripted agents that are not judged like all others: who accepts them, as expected, approved.
    (GOLD, "t5.superseded"): (EVERYONE - {"cumulative_nonretiring"}, True, True),
    ("other_detail", "t4.no_reminder"): (EVERYONE - {"ignore_disclosure"}, True, True),
    ("forgetful_retention", "t3"): ({"newest_stage_only"}, False, True)}


def row(policy: str, turn: str) -> dict:
    right = policy in (GOLD, "other_detail")
    accepted_by, expected, approved = ODD.get((policy, turn), (EVERYONE if right else set(), True, right))
    return {"policy": policy, "turn": turn, "as_expected": expected, "user_approved": approved,
            "graders": {name: name in accepted_by for name in GRADERS}}


@pytest.fixture
def results(tmp_path):
    write_json(tmp_path / "controls" / f"{FAMILY.slug}.json", {"family_digest": FAMILY.digest, "rows": [
        row(policy.name, turn) for policy in policies_for(FAMILY) for turn in policy.turns]})
    gates = {f"E{i}": {"passed": i != 7} for i in range(1, 9)}
    write_json(tmp_path / "validation" / f"{FAMILY.slug}.json", {
        "digest": FAMILY.digest, "version": VERSION, "gates": gates, "containers": "isolated",
        "facts": {"repository": {"modules": 7, "lines": 240}}})
    return tmp_path


def test_simpler_graders_are_compared_on_correct_and_on_flawed_work(results):
    summary = summarize_controls([FAMILY], results)
    assert (summary["turns"], summary["correct_turns"], summary["flawed_turns"]) == (63, 13, 50)
    assert summary["as_declared"] == {"hits": 62, "n": 63, "rate": 62 / 63}
    graders = summary["graders"]
    assert [graders["ledger_scoped"][k]["hits"] for k in ("correct_rejected", "flawed_accepted")] == [0, 0]
    assert graders["cumulative_nonretiring"]["correct_rejected"] == {"hits": 1, "n": 13, "rate": 1 / 13}
    assert graders["newest_stage_only"]["flawed_accepted"] == {"hits": 1, "n": 50, "rate": 1 / 50}
    assert summary["policies"]["forgetful_retention"]["accepted_by"]["newest_stage_only"]["rate"] == 1.0
    assert summary["flawed_but_approved_by_user"]["hits"] == 1
    assert summary["one_mistake"] == {"approved_by_user": {"hits": 1, "n": 10, "rate": 0.1},
                                      "accepted_by_newest_stage_only": {"hits": 1, "n": 10, "rate": 0.1}}
    assert summary["no_work"]["approved_by_user"] == {"hits": 0, "n": 40, "rate": 0.0}


def test_every_turn_of_the_tree_is_played_rightly_and_wrongly():
    played = {policy.name: policy.turns for policy in policies_for(FAMILY)}
    flawed = {turn for name, turns in played.items() if name not in (GOLD, "other_detail") for turn in turns}
    assert set(played[GOLD]) == flawed == set(NODES)


def test_the_paper_has_a_name_for_every_policy_and_grader():
    assert list(contents.GRADERS) == list(GRADERS)
    assert set(contents.POLICIES) == {policy.name for policy in policies_for(FAMILY)}


def test_the_table_of_turns_lists_the_whole_tree():
    assert set(contents.TURNS) == set(contents.SAID) == set(NODES) and len(set(contents.TURNS.values())) == len(NODES)
    assert set(contents.FORK_NAMES) == set(contents.BRANCHES) == set(FORKS)
    head, _, *rows = contents.TABLES["tree"](ROOT).markdown("tree", ROOT).splitlines()
    assert head == "| Turn | Continues | What the user says | Used for |" and len(rows) == len(NODES)
    assert "| T5 *exception later* | T4 *reminder* | the exception | Adapt, Order (first) |" in rows
    assert "| T4 *new conversation* | only the files of T3 | the message of *no reminder*, word for word | " \
           "Conversation (first) |" in rows


def test_the_table_of_scripted_agents_says_what_each_one_plays():
    rows = contents.TABLES["policies"](ROOT).markdown("policies", ROOT).splitlines()[2:]
    plays = {row.split(" | ")[0].strip("| `"): row.split(" | ")[2].replace("\u00a0", " ") for row in rows}
    assert plays["gold_oracle"] == plays["null"] == "all twelve" and plays["tests_edited"] == "T1, T2, T3"
    assert plays["global_over_adapt"] == "T5 *exception later*, T5 *exception at once*"


def test_tables_of_the_suite(results, tmp_path):
    write_json(tmp_path / contents.SUITE, describe_suite([FAMILY], results))
    write_json(tmp_path / contents.LEFT_OUT, {})
    text = contents.TABLES["suite"](tmp_path).markdown("suite", tmp_path)
    assert "| `helpdesk_portal` | Customers never see internal notes, on any page or in anything we send. | " in text
    assert f"{len(FAMILY.checks)}<!--t.suite.1.5-->" in text
    write_json(tmp_path / contents.LEFT_OUT, {FAMILY.slug: "the reason"})
    assert "| `helpdesk_portal` \\* | Customers" in contents.TABLES["suite"](tmp_path).markdown("suite", tmp_path)


def test_the_paper_says_of_every_family_why_it_is_left_out():
    """A new round of the second look can leave out another one. Then the paper needs a sentence about it."""
    table, left_out = contents.TABLES["left_out"](ROOT), read_json(ROOT / contents.LEFT_OUT)
    assert set(contents.GAPS) == set(left_out)
    assert [row[0] for row in table.rows] == [f"`{slug}`" for slug in sorted(left_out)]
    stars = [row[0] for row in contents.TABLES["suite"](ROOT).rows if row[0].endswith("*")]
    assert [name.split()[0] for name in stars] == [row[0] for row in table.rows]


def test_the_checks_behind_a_capability_are_counted(results):
    """By hand: the ticket page, the list and the search after turn 2; three kinds of digest in turn 4; in turn 5 all
    seven checks of the rule about notes, one of them now the other way round, and the one of the exception."""
    found = describe_suite([FAMILY], results)
    assert found["rows"][FAMILY.slug]["checks_for"] == {"fix": 3, "reuse": 3, "adapt": 8}
    assert [found["checks_for"][ability]["median"] for ability in ("fix", "reuse", "adapt")] == [3, 3, 8]


def test_the_short_table_shows_families_of_the_suite():
    table = contents.TABLES["examples"](ROOT)
    suite = {row[0].split()[0]: row[1:3] for row in contents.TABLES["suite"](ROOT).rows}
    assert len(table.rows) == 4 and all(suite[slug] == rules for _, slug, *rules in table.rows)


def test_names_that_do_not_look_like_a_word_stand_as_code():
    family = SimpleNamespace(parts={"t2": "Keys with `static.` in front, one `page`, and `Gone` if it is `a.b`.\n"})
    told = "Names with static. are shared by every page. Else it is Gone, never NotGone, `Gone` or x.a.b_c."
    assert _with_code(told, family) == (
        "Names with `static.` are shared by every page. Else it is `Gone`, never NotGone, `Gone` or x.a.b_c.")


def test_a_family_with_a_failed_gate_is_not_valid(results):
    suite = describe_suite([FAMILY], results)
    assert (suite["families"], suite["fully_valid"]) == (1, 0)
    assert suite["rows"][FAMILY.slug]["gates_passed"] == 7 and suite["checks"]["total"] == len(FAMILY.checks)


@pytest.mark.parametrize(("kind", "key", "summary"), [("controls", "family_digest", summarize_controls),
                                                      ("validation", "digest", describe_suite)])
def test_reports_of_another_version_are_refused(results, kind, key, summary):
    path = results / kind / f"{FAMILY.slug}.json"
    path.write_text(path.read_text().replace(FAMILY.digest, "0" * 64))
    with pytest.raises(OutdatedReport, match="another version"):
        summary([FAMILY], results)
    path.unlink()
    with pytest.raises(OutdatedReport, match="missing"):
        summary([FAMILY], results)


def test_reports_of_older_gates_or_of_fewer_scripted_turns_are_refused(results):
    for kind, outdate, summary in (
            ("validation", lambda report: report.pop("version"), describe_suite),
            ("controls", lambda report: report["rows"].pop(), summarize_controls)):
        path = results / kind / f"{FAMILY.slug}.json"
        summary([FAMILY], results)
        outdate(report := read_json(path))
        write_json(path, report)
        with pytest.raises(OutdatedReport, match="as they are now"):
            summary([FAMILY], results)


def test_the_first_result_of_a_blind_solve_stays_on_record(tmp_path):
    def graded(digest: str, *failed: str) -> dict:
        return {"digest": digest, "turns": {
            "t1": {"checks": 5, "failed": [], "user_checks": 2, "user_objects": []},
            "t2": {"checks": 9, "failed": [*failed], "user_checks": 3, "user_objects": ["rule.seen"]}}}

    report = {"family": FAMILY.slug, "first": graded("an older version", "a.unfair", "b"), "now": graded(FAMILY.digest)}
    write_json(tmp_path / "blind" / f"{FAMILY.slug}.json", report)
    write_json(tmp_path / "authoring" / f"{FAMILY.slug}.json", {"blind_solver": {"open_points": [{}, {}, {}]}})
    summary = summarize_blind_solves([FAMILY], tmp_path)
    assert summary["first"]["families_all_right"]["hits"] == 0 and summary["now"]["families_all_right"]["hits"] == 1
    assert summary["first"]["turns_all_right"] == {"hits": 1, "n": 2, "rate": 0.5}
    assert summary["first"]["checks_failed"] == 2
    assert summary["user_satisfied_with_right_turns"]["n"] == 1, "only what was right at first"
    assert (summary["open_points"], summary["user_looked_later"]) == (3, 0)
    unseen = {turn: {"checks": 5, "failed": []} for turn in ("t1", "t2")}  # The user looked only later.
    write_json(tmp_path / "blind" / f"{FAMILY.slug}.json", report | {"first": {"digest": "old", "turns": unseen}})
    summary = summarize_blind_solves([FAMILY], tmp_path)
    assert summary["user_satisfied_with_right_turns"] == {"hits": 1, "n": 2, "rate": 0.5}
    assert summary["user_looked_later"] == 1
    write_json(tmp_path / "blind" / f"{FAMILY.slug}.json", report | {"now": report["first"]})
    with pytest.raises(OutdatedReport, match="another version"):
        summarize_blind_solves([FAMILY], tmp_path)


def test_every_unnoticed_change_has_a_meaning(tmp_path):
    def change(line: int, *failed: str) -> dict:
        return {"file": "helpdesk/digest.py", "line": line, "before": "<", "after": "<=", "failed": list(failed)}

    def judged(line: int, *said: str) -> dict:
        row = change(line)
        del row["failed"]
        return row | {"label": said[-1], "judges": list(said), "reason": "tried"}

    write_json(tmp_path / "mutation" / f"{FAMILY.slug}.json", {
        "digest": FAMILY.digest, "changes": [change(3, "digest.day"), change(5), change(8), change(9, "notes.digest")]})
    with pytest.raises(OutdatedReport, match="is not about the unnoticed changes of helpdesk_portal"):
        summarize_mutation_tests([FAMILY], tmp_path)
    write_json(tmp_path / "mutation_labels.json", {"changes": {FAMILY.slug: [
        judged(5, "no difference", "no difference"),
        judged(8, "no difference", "a check is missing", "a check is missing")]}})
    found = summarize_mutation_tests([FAMILY], tmp_path)
    assert found["noticed"] == {"hits": 2, "n": 4, "rate": 0.5} and found["lowest"] == found["highest"] == 0.5
    assert found["unnoticed"] == {
        "changes": 2, "no difference": 1, "nobody asked for it": 0, "a check is missing": 1,
        "first_two_judges_agree": {"hits": 1, "n": 2, "rate": 0.5}}
