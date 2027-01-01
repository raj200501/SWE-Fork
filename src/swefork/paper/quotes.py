"""Quotes from stored turns, for the case studies. Nobody types them, so nobody can change them by accident.

``paper/quotes.json`` says what to quote::

    {"digest.code": {"turn": "pilot-v1/<model>/<family>.r1.t4.no_reminder", "show": "file",
                     "path": "helpdesk/digest.py", "from": "def daily_digest", "lines": 12}}

``show`` is one of: message (what the user said, with ``from`` only the paragraph that starts like this), handover
(what the agent said when it had finished), commands (all shell commands of the turn that contain the text ``with``),
file (lines of a file as the agent left it), wrong (the failed checks with the value that was seen, or only ``check``).
"""
from __future__ import annotations

from pathlib import Path
from textwrap import dedent
from typing import Any

from swefork.analysis.outcomes import Attempt
from swefork.checkpoints import Store
from swefork.families import load_families
from swefork.sandbox.tree import File
from swefork.util.jsonio import read_json

WIDEST = 100  # Longer lines of code run over the margin of the page.


class QuoteError(ValueError):
    """A quote cannot be found."""


def _marked(text: str) -> str:
    return "".join(f"> {line}".rstrip() + "\n" for line in text.strip().splitlines())


def _code(lines: list[str], where: str) -> str:
    if long := [line for line in lines if len(line) > WIDEST]:
        raise QuoteError(f"{where}: too long for the page: {long[0]}")
    return "```\n" + "\n".join(lines) + "\n```\n"


def _lines(text: str, first: str, count: int, where: str) -> str:
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip().startswith(first)]
    if len(starts) != 1:
        raise QuoteError(f"{where}: {len(starts)} lines start with {first!r}")
    return _code(dedent("\n".join(lines[starts[0]:starts[0] + count])).rstrip().splitlines(), where)


def wrong(attempt: Attempt, only: str | None, name: str) -> str:
    """What the failed checks of the first submission saw, or only one of them, and what they wanted."""
    look = attempt.first
    failed = sorted(look.grade.violations) if look.grade else []
    lines: list[str] = []
    for check in [check for check in failed if only in (None, check)]:
        verdict, wanted = look.verdicts[check], attempt.family.checks[check]
        seen = verdict.status if verdict.seen is None and verdict.status != "ok" else repr(verdict.seen)
        asked = repr(wanted.expected) if wanted.judge == "equals" else f"{wanted.judge} {wanted.expected!r}"
        lines += [check, f"  saw     {seen}", f"  wanted  {asked}"]
    if not lines:
        raise QuoteError(f"{name}: no such failed check")
    return _code(lines, name)


def quote(root: Path, name: str) -> str:
    """The Markdown of one quote, read from the results again."""
    wanted: dict[str, Any] = read_json(root / "paper" / "quotes.json")[name]
    experiment, _, job = wanted["turn"].partition("/")
    folder = root / "results" / "live" / experiment
    record = read_json(folder / "attempts" / f"{job}.json")
    first, show = record["submissions"][0], wanted["show"]
    if show == "message":
        text = "\n\n".join(part["text"] for part in record["conversation"][0]["parts"] if "text" in part)
        if "from" in wanted:
            paragraphs = [p for p in text.split("\n\n") if p.startswith(wanted["from"])]
            if len(paragraphs) != 1:
                raise QuoteError(f"{name}: {len(paragraphs)} paragraphs start with {wanted['from']!r}")
            text = paragraphs[0]
        return _marked(text)
    if show == "handover":
        return _marked(first["summary"] or "(nothing)")
    if show == "commands":
        calls = [part.get("functionCall", {}) for item in record["conversation"] for part in item["parts"]]
        run = [call["args"].get("command", "") for call in calls if call.get("name") == "run_bash"]
        found = [command for command in run if wanted["with"] in command]
        if not found:
            raise QuoteError(f"{name}: no command contains {wanted['with']!r}")
        return _code(found, name)
    if show == "file":
        node = Store(folder / "store").get_tree(first["tree"]).under("workspace").get(wanted["path"])
        if not isinstance(node, File):
            raise QuoteError(f"{name}: {wanted['path']} does not exist")
        return _lines(node.data.decode("utf-8"), wanted["from"], wanted["lines"], f"{name}: {wanted['path']}")
    if show == "wrong":
        family, = load_families(root / "fixtures" / "families", [record["family"]])
        return wrong(Attempt(record, family), wanted.get("check"), name)
    raise QuoteError(f"{name}: cannot show {show!r}")
