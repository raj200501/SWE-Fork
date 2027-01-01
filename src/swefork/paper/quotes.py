"""Quotes from stored turns, for the case studies. Nobody types them, so nobody can change them by accident.

``paper/quotes.json`` says what to quote::

    {"digest.code": {"turn": "pilot-v1/<model>/<family>.r1.t4.no_reminder", "show": "file",
                     "path": "helpdesk/digest.py", "from": "def daily_digest", "lines": 12}}

``show`` is one of: message (what the user said), handover (what the agent said when it had finished),
file (lines of a file as the agent left it), wrong (the failed checks with the value that was seen).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from swefork.analysis.outcomes import Attempt
from swefork.analysis.transcript import faults
from swefork.checkpoints import Store
from swefork.families import load_families
from swefork.sandbox.tree import File
from swefork.util.jsonio import read_json


class QuoteError(ValueError):
    """A quote cannot be found."""


def _marked(text: str) -> str:
    return "".join(f"> {line}".rstrip() + "\n" for line in text.strip().splitlines())


def _lines(text: str, first: str, count: int, where: str) -> str:
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip().startswith(first)]
    if len(starts) != 1:
        raise QuoteError(f"{where}: {len(starts)} lines start with {first!r}")
    return "```\n" + "\n".join(lines[starts[0]:starts[0] + count]).rstrip() + "\n```\n"


def quote(root: Path, name: str) -> str:
    """The Markdown of one quote, read from the results again."""
    wanted: dict[str, Any] = read_json(root / "paper" / "quotes.json")[name]
    experiment, _, job = wanted["turn"].partition("/")
    folder = root / "results" / "live" / experiment
    record = read_json(folder / "attempts" / f"{job}.json")
    first, show = record["submissions"][0], wanted["show"]
    if show == "message":
        return _marked("\n\n".join(part["text"] for part in record["conversation"][0]["parts"] if "text" in part))
    if show == "handover":
        return _marked(first["summary"] or "(nothing)")
    if show == "file":
        node = Store(folder / "store").get_tree(first["tree"]).under("workspace").get(wanted["path"])
        if not isinstance(node, File):
            raise QuoteError(f"{name}: {wanted['path']} does not exist")
        return _lines(node.data.decode("utf-8"), wanted["from"], wanted["lines"], f"{name}: {wanted['path']}")
    if show == "wrong":
        family, = load_families(root / "fixtures" / "families", [record["family"]])
        attempt = Attempt(record, family)
        return "".join(f"{line}\n" for line in faults(attempt, attempt.first))
    raise QuoteError(f"{name}: cannot show {show!r}")
