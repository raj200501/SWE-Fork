"""What the task suite consists of, and what its validation and the scripted agents showed."""
from __future__ import annotations

import statistics
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from swefork.families import Family
from swefork.grading import GRADERS
from swefork.policies import GOLD
from swefork.util.jsonio import read_json

# Scripted agents whose work is right as far as they were told. All others have a known flaw.
CORRECT = (GOLD, "other_detail")


class OutdatedReport(ValueError):
    """A report does not belong to the family as it is now."""


def _report(folder: Path, family: Family, digest_key: str) -> dict[str, Any]:
    path = folder / f"{family.slug}.json"
    if not path.exists():
        raise OutdatedReport(f"{path} is missing")
    report = read_json(path)
    if report[digest_key] != family.digest:
        raise OutdatedReport(f"{path} was written for another version of the family")
    return report


def _spread(values: Sequence[float]) -> dict[str, float]:
    return {"min": min(values), "median": statistics.median(values), "max": max(values), "total": sum(values)}


def describe_suite(families: Sequence[Family], results: Path) -> dict[str, Any]:
    """Size of every family, and whether it passed all gates in isolated containers."""
    rows: dict[str, dict[str, Any]] = {}
    for family in families:
        report = _report(results / "validation", family, "digest")
        facts = report["facts"]
        words = [len(text.split()) for text in family.parts.values()]
        rows[family.slug] = {
            "title": family.title, "domain": family.domain, "standing_rule": family.standing.version.text,
            "exception": family.exception.version.text, "modules": facts["repository"]["modules"],
            "lines": facts["repository"]["lines"], "checks": len(family.checks), "probes": len(family.probe_names),
            "user_checks": len(family.user_checks), "places_of_rule": len(family.standing.version.scopes),
            "words": sum(words), "containers": report["containers"],
            "gates_passed": sum(gate["passed"] for gate in report["gates"].values()), "gates": len(report["gates"])}
    columns = ("modules", "lines", "checks", "probes", "user_checks", "places_of_rule", "words")
    return {"families": len(rows), "domains": len({row["domain"] for row in rows.values()}),
            "fully_valid": sum(row["gates_passed"] == row["gates"] and row["containers"] == "isolated"
                               for row in rows.values()),
            **{column: _spread([row[column] for row in rows.values()]) for column in columns}, "rows": rows}


def _share(rows: Iterable[bool]) -> dict[str, Any]:
    values = list(rows)
    return {"hits": sum(values), "n": len(values), "rate": sum(values) / len(values) if values else None}


def summarize_controls(families: Sequence[Family], results: Path) -> dict[str, Any]:
    """Were all scripted agents graded as they must be, and how would simpler graders have judged them?"""
    rows = [row for family in families for row in _report(results / "controls", family, "family_digest")["rows"]]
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
        "flawed_but_approved_by_user": _share(row["user_approved"] for row in wrong)}
