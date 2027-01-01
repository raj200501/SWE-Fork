"""Reads the file with all changes. The README describes what it looks like."""
from datetime import date
from pathlib import Path

from changelog.model import KINDS, Advisory, BadEntry, Entry, Release


def _entry(line: str) -> Entry:
    kind, visibility, ticket, component, author, text, *more = [column.strip() for column in line.split("|")]
    if kind not in KINDS:
        raise BadEntry(f"{ticket}: unknown kind {kind!r}")
    advisory = Advisory(more[0], date.fromisoformat(more[1])) if more else None
    return Entry(kind, visibility, ticket, component, author, text, advisory)


def _version(text: str) -> str:
    """Two digits for every part, so that 1.10 is not the same as 1.1."""
    return ".".join(part.zfill(2) for part in text.split("."))


def parse_changes(text: str) -> list[Release]:
    releases: list[Release] = []
    for line in text.splitlines():
        if line.startswith("=="):
            version, released = line.strip("= ").split()
            releases.append(Release(_version(version), date.fromisoformat(released)))
        elif line.strip() and not line.startswith("#"):
            releases[-1].entries.append(_entry(line))
    return releases


def load_changes(path: str | Path) -> list[Release]:
    return parse_changes(Path(path).read_text(encoding="utf-8"))
