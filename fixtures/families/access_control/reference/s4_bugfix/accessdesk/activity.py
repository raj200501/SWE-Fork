"""Figures for the annual meeting."""
from __future__ import annotations

from collections import Counter

from accessdesk.desk import Desk


def downloads_by_person(desk: Desk) -> list[tuple[str, int]]:
    """Name and number of downloads of everyone who has downloaded something, sorted by name."""
    counts = Counter(entry.login for entry in desk.journal.entries if entry.action == "download")
    return [(person.name, counts[person.login]) for person in desk.people.everyone() if person.login in counts]
