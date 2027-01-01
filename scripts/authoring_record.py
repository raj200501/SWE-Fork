#!/usr/bin/env python3
"""Record how each task family was made: time, tokens, and what the agents reported.

Three AI coding agents worked on every family, one after the other. The author wrote it. The reviewer
solved it, tried wrong solutions on its checks and repaired it; the reviewer had read a summary by the
author, so that solution was not blind. The blind solver got only the messages and the starting
repository (scripts/blind_solve.py, which also grades what came back).

This script reads the local transcripts of those agents. The transcripts are not published, the
records in results/authoring are.

    scripts/authoring_record.py <folder of a workflow run>...
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from swefork.util.jsonio import read_json, read_lines, write_json

ROOT = Path(__file__).resolve().parents[1]
WHERE = "on a machine with four processors that was shared with other agents"
SCRATCH = re.compile(r"/tmp/[\w./-]*?/scratchpad/")  # Nobody else has these folders.
HERE = re.compile(re.escape(f"{ROOT}/"))


def _effort(transcript: Path, families: int = 1) -> dict[str, Any]:
    """Time and tokens of one agent, divided by the number of families it worked on."""
    rows = read_lines(transcript)
    times = [datetime.fromisoformat(row["timestamp"]) for row in rows if "timestamp" in row]
    # One reply is stored as several lines that repeat its usage.
    usage = {row["message"]["id"]: row["message"]["usage"] for row in rows if row.get("type") == "assistant"}
    return {"minutes": round((max(times) - min(times)).total_seconds() / 60 / families, 1),
            "replies": round(len(usage) / families),
            "output_tokens": round(sum(u["output_tokens"] for u in usage.values()) / families)}


def _opened(transcript: Path, slug: str) -> bool:
    """Did this agent touch the folder of the family, where the solutions and checks are?"""
    calls = [json.dumps(part.get("input")) for row in read_lines(transcript) if row.get("type") == "assistant"
             for part in row["message"]["content"] if part.get("type") == "tool_use"]
    return any(f"families/{slug}" in call or "fixtures" in call for call in calls)


def _review(result: dict[str, Any]) -> dict[str, Any]:
    return {"first_results": {row["turn"]: row["failed_checks"] for row in result["blind_results"]},
            "verdict": result["verdict"], "changes": result["changes_made"],
            "remaining_concerns": result["remaining_concerns"]}


def collect(runs: list[Path]) -> dict[str, dict[str, Any]]:
    table: dict[str, dict[str, Any]] = {}
    for run in runs:
        journal = read_lines(run / "journal.jsonl")
        label = {row["agentId"]: row["label"] for row in journal if row["type"] == "started"}
        for row in journal:
            if row["type"] != "result" or not (result := row["result"]):
                continue
            transcript = run / f"agent-{row['agentId']}.jsonl"
            task, _, slug = label[row["agentId"]].partition(":")
            if task == "write":
                table.setdefault(slug, {})["author"] = _effort(transcript)
            elif task == "solve":
                table.setdefault(slug, {})["reviewer"] = _effort(transcript) | _review(result)
            elif task == "blind":
                for project in result["projects"]:
                    table.setdefault(project["slug"], {})["blind_solver"] = _effort(
                        transcript, len(result["projects"])) | {
                        "opened_the_family": _opened(transcript, project["slug"]),
                        "open_points": project["open_points"], "odd_wording": project["odd_wording"]}
    return table


def main(runs: list[str]) -> int:
    for slug, record in sorted(collect([Path(run) for run in runs]).items()):
        if {"author", "reviewer", "blind_solver"} <= record.keys():
            target = ROOT / "results" / "authoring" / f"{slug}.json"
            record = {"family": slug, "agents": f"AI coding agents {WHERE}"} | record
            record = json.loads(HERE.sub("", SCRATCH.sub("(scratch folder)/", json.dumps(record))))
            if not target.exists() or read_json(target) != record:
                write_json(target, record)
                print(slug, {who: record[who]["minutes"] for who in ("author", "reviewer", "blind_solver")})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
