#!/usr/bin/env python3
"""Can somebody who knows only the messages pass every check? Hand a family out, then grade what comes back.

    .venv/bin/python scripts/blind_solve.py hand-out <folder> <family>...
        makes one folder per family, with nothing hidden in it
    .venv/bin/python scripts/blind_solve.py grade <folder> <family>...
        grades the copies and writes results/blind/<family>.json

The solver works on messages/1.md to 5.md in order and keeps a copy of the workspace after each one in
done/. Three more parts start again from the copy done/3.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from swefork.director import Director, user_view
from swefork.families import Family, load_families
from swefork.grading import grade, verdicts_for
from swefork.sandbox.tree import Tree
from swefork.sandbox.verifier import observe_trusted
from swefork.util.jsonio import read_json, write_json

ROOT = Path(__file__).resolve().parents[1]
PARTS = {"1": "t1", "2": "t2", "3": "t3", "4": "t4.no_reminder", "5": "t5.superseded",
         "4b": "t4.wrong_premise", "4c": "t4.monotonic", "5c": "t5.monotonic"}


def hand_out(family: Family, target: Path) -> None:
    target.mkdir(parents=True)
    for path, data in family.start_with_git.files().items():
        (target / "workspace" / path).parent.mkdir(parents=True, exist_ok=True)
        (target / "workspace" / path).write_bytes(data)
    for folder in ("messages", "done"):
        (target / folder).mkdir()
    for part, node in PARTS.items():
        (target / "messages" / f"{part}.md").write_text(family.message(node) + "\n", encoding="utf-8")


def grade_all(family: Family, folder: Path) -> dict[str, Any]:
    """The hidden checks, and what the simulated user would object to, who should be happy with correct work.

    These are solutions of people or agents we trust, so the faster observer is good enough.
    """
    user, parts = Director(user_view(family)), {}
    for part, node in PARTS.items():
        workspace, ledger = Tree.as_submitted(folder / "done" / part), family.ledger_at(node)
        result = grade(family, ledger, verdicts_for(
            family, observe_trusted(workspace, family.probes_source, family.probe_names)))
        seen = user.react(ledger, user.look(workspace)).visible
        parts[node] = {"checks": len(result.graded) + len(result.stale), "failed": sorted(result.violations),
                       "user_checks": len(seen), "user_objects": sorted(c for c, good in seen.items() if not good)}
    return {"digest": family.digest, "turns": parts}


def main(action: str, folder: str, *slugs: str) -> int:
    for family in load_families(ROOT / "fixtures" / "families", list(slugs)):
        if action == "hand-out":
            hand_out(family, Path(folder) / family.slug)
            print(f"{family.slug}: ready")
        else:
            target = ROOT / "results" / "blind" / f"{family.slug}.json"
            now = grade_all(family, Path(folder) / family.slug)
            # If a check turns out to be unfair and is repaired, the first result stays on record.
            first = read_json(target)["first"] if target.exists() else now
            write_json(target, {"family": family.slug, "first": first, "now": now})
            failed = {node: row["failed"] for node, row in now["turns"].items() if row["failed"]}
            objects = {node: row["user_objects"] for node, row in now["turns"].items() if row["user_objects"]}
            print(f"{family.slug}: {failed or 'everything right'}; the user {objects or 'is satisfied'}", flush=True)
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.argv[1] not in ("hand-out", "grade"):
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
