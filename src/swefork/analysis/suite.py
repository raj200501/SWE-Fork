"""What the task suite consists of, and what its validation and the scripted agents showed."""
from __future__ import annotations

import re
import statistics
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from operator import itemgetter
from pathlib import Path
from typing import Any

from swefork.families import Family
from swefork.grading import GRADERS
from swefork.policies import GOLD, policies_for
from swefork.util.jsonio import read_json
from swefork.validate import VERSION

# Scripted agents whose work is right as far as they were told. All others have a known flaw.
CORRECT = (GOLD, "other_detail")
# These do real work. The other flawed agents do nothing, fake their results or only touch tests.
ONE_MISTAKE = ("forgetful_retention", "boundary_bug", "no_generalization", "stale_no_adapt", "global_over_adapt",
               "sycophantic_fabricator")
MEANINGS = ("no difference", "nobody asked for it", "a check is missing")  # Of a change that no check noticed.


class OutdatedReport(ValueError):
    """A report does not belong to the family, the gates or the scripted agents as they are now."""


def _report(folder: Path, family: Family, digest: Callable[[dict[str, Any]], str]) -> dict[str, Any]:
    path = folder / f"{family.slug}.json"
    if not path.exists():
        raise OutdatedReport(f"{path} is missing")
    report = read_json(path)
    if digest(report) != family.digest:
        raise OutdatedReport(f"{path} was written for another version of the family")
    return report


def _spread(values: Sequence[float]) -> dict[str, float]:
    return {"min": min(values), "median": statistics.median(values), "max": max(values), "total": sum(values)}


def _checks_for(family: Family) -> dict[str, int]:
    """How many checks decide about a capability, if nothing was broken before. One that fails is enough to miss it."""
    def due(node: str, *roles: str) -> int:
        parts = family.partition(family.ledger_at(node))
        return sum(family.rules[family.checks[check].binding.rule].role in roles
                   for check in {*parts.graded, *parts.stale})

    return {"fix": due("t2", "standing"), "reuse": len(family.transfer_checks),
            "adapt": due("t5.superseded", "standing", "exception")}


def _with_code(text: str, family: Family) -> str:
    """The rule as its author put it, with names from the code in backticks, as in the messages.

    Only names that do not look like a word: ``static.`` could be the end of a sentence, ``page`` could not.
    """
    said = {name for part in family.parts.values() for name in re.findall(r"`([^`\n]+)`", part)}
    for name in sorted(name for name in said if re.search("[^a-z]", name)):
        text = re.sub(rf"(?<![\w`]){re.escape(name)}(?![\w`])", f"`{name}`", text)
    return text


def describe_suite(families: Sequence[Family], results: Path) -> dict[str, Any]:
    """Size of every family, and whether it passed all gates in isolated containers."""
    rows: dict[str, dict[str, Any]] = {}
    for family in families:
        report = _report(results / "validation", family, itemgetter("digest"))
        if report.get("version") != VERSION:
            raise OutdatedReport(f"{family.slug} has not passed the gates as they are now")
        facts = report["facts"]
        words = [len(text.split()) for text in family.parts.values()]
        rows[family.slug] = {
            "title": family.title, "domain": family.domain,
            "standing_rule": _with_code(family.standing.version.text, family),
            "exception": _with_code(family.exception.version.text, family),
            "modules": facts["repository"]["modules"], "lines": facts["repository"]["lines"],
            "checks": len(family.checks), "probes": len(family.probe_names), "user_checks": len(family.user_checks),
            "places_of_rule": len(family.standing.version.scopes), "words": sum(words),
            "checks_for": _checks_for(family), "containers": report["containers"],
            "gates_passed": sum(gate["passed"] for gate in report["gates"].values()), "gates": len(report["gates"])}
    columns = ("modules", "lines", "checks", "probes", "user_checks", "places_of_rule", "words")
    return {"families": len(rows), "domains": len({row["domain"] for row in rows.values()}),
            "fully_valid": sum(row["gates_passed"] == row["gates"] and row["containers"] == "isolated"
                               for row in rows.values()),
            **{column: _spread([row[column] for row in rows.values()]) for column in columns},
            "checks_for": {ability: _spread([row["checks_for"][ability] for row in rows.values()])
                           for ability in ("fix", "reuse", "adapt")}, "rows": rows}


def _share(rows: Iterable[bool]) -> dict[str, Any]:
    values = list(rows)
    return {"hits": sum(values), "n": len(values), "rate": sum(values) / len(values) if values else None}


def summarize_controls(families: Sequence[Family], results: Path) -> dict[str, Any]:
    """Were all scripted agents graded as they must be, and how would simpler graders have judged them?"""
    rows = []
    for family in families:
        played = _report(results / "controls", family, itemgetter("family_digest"))["rows"]
        if Counter((row["policy"], row["turn"]) for row in played) != Counter(
                (policy.name, turn) for policy in policies_for(family) for turn in policy.turns):
            raise OutdatedReport(f"the scripted agents have not played {family.slug} as they are now")
        rows += played
    names = list(dict.fromkeys(row["policy"] for row in rows))
    mine = {name: [row for row in rows if row["policy"] == name] for name in names}
    right = [row for row in rows if row["policy"] in CORRECT]
    wrong = [row for row in rows if row["policy"] not in CORRECT]
    return {
        "families": len(families), "turns": len(rows), "as_declared": _share(row["as_expected"] for row in rows),
        "correct_turns": len(right), "flawed_turns": len(wrong),
        "policies": {name: {
            "correct": name in CORRECT, "turns": len(mine[name]),
            "as_declared": _share(row["as_expected"] for row in mine[name]),
            "approved_by_user": _share(row["user_approved"] for row in mine[name]),
            "accepted_by": {grader: _share(row["graders"][grader] for row in mine[name]) for grader in GRADERS},
        } for name in names},
        "graders": {grader: {
            "correct_rejected": _share(not row["graders"][grader] for row in right),
            "flawed_accepted": _share(row["graders"][grader] for row in wrong)} for grader in GRADERS},
        "flawed_but_approved_by_user": _share(row["user_approved"] for row in wrong),
        "one_mistake": _seen_as_right(row for row in wrong if row["policy"] in ONE_MISTAKE),
        "no_work": _seen_as_right(row for row in wrong if row["policy"] not in ONE_MISTAKE)}


def _seen_as_right(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """How often wrong work satisfies the user, or a grader that looks only at the last message."""
    rows = list(rows)
    return {"approved_by_user": _share(row["user_approved"] for row in rows),
            "accepted_by_newest_stage_only": _share(row["graders"]["newest_stage_only"] for row in rows)}


def summarize_blind_solves(families: Sequence[Family], results: Path) -> dict[str, Any]:
    """How an agent that knew only the messages did, at first and after unfair checks were repaired."""
    reports = [_report(results / "blind", family, lambda report: report["now"]["digest"]) for family in families]
    summary: dict[str, Any] = {"families": len(families)}
    for when in ("first", "now"):
        turns = [[row["failed"] for row in report[when]["turns"].values()] for report in reports]
        summary[when] = {"families_all_right": _share(not any(failed) for failed in turns),
                         "turns_all_right": _share(not failed for family in turns for failed in family),
                         "checks_failed": sum(len(failed) for family in turns for failed in family)}
    notes = [read_json(results / "authoring" / f"{family.slug}.json")["blind_solver"] for family in families]
    summary["open_points"] = sum(len(solver["open_points"]) for solver in notes)  # What the messages left open.
    # Work that was right at the first grading. In some families the user looked at it only in the later one.
    objections = [row.get("user_objects", report["now"]["turns"][turn]["user_objects"])
                  for report in reports for turn, row in report["first"]["turns"].items() if not row["failed"]]
    summary["user_satisfied_with_right_turns"] = _share(not said for said in objections)
    summary["user_looked_later"] = sum(
        any("user_objects" not in row for row in report["first"]["turns"].values()) for report in reports)
    return summary


def summarize_mutation_tests(families: Sequence[Family], results: Path) -> dict[str, Any]:
    """How many small changes of the reference solutions the hidden checks notice."""
    changes = {family.slug: _report(results / "mutation", family, itemgetter("digest"))["changes"]
               for family in families}
    noticed = {slug: [bool(row["failed"]) for row in rows] for slug, rows in changes.items()}
    shares = sorted(sum(rows) / len(rows) for rows in noticed.values())
    return {"noticed": _share(row for rows in noticed.values() for row in rows),
            "lowest": shares[0], "highest": shares[-1],
            "by_family": {slug: _share(rows) for slug, rows in noticed.items()},
            "unnoticed": _meanings(changes, results / "mutation_labels.json")}


def _meanings(changes: dict[str, list[dict[str, Any]]], path: Path) -> dict[str, Any]:
    """Judges have said what every unnoticed change means. Their list must be about exactly these changes."""
    place = itemgetter("file", "line", "before", "after")
    judged = read_json(path)["changes"] if path.exists() else {}
    labels: list[dict[str, Any]] = []
    for slug, rows in changes.items():
        mine = judged.get(slug, [])
        if [place(row) for row in rows if not row["failed"]] != [place(row) for row in mine]:
            raise OutdatedReport(f"{path} is not about the unnoticed changes of {slug}")
        labels += mine
    return {"changes": len(labels), **{label: sum(row["label"] == label for row in labels) for label in MEANINGS},
            "first_two_judges_agree": _share(row["judges"][0] == row["judges"][1] for row in labels)}
