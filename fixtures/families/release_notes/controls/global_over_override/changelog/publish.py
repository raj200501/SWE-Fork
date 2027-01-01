"""What holds for every list of changes that people outside the company get to read."""
from collections.abc import Iterable
from datetime import date

from changelog.model import BadEntry, Entry


def publishable(entries: Iterable[Entry]) -> list[Entry]:
    """The public entries, security first. The rest keeps its order.

    Raises BadEntry if a security entry among them has no advisory yet.
    """
    public = [entry for entry in entries if entry.visibility == "public"]
    for entry in public:
        if entry.kind == "security" and entry.advisory is None:
            raise BadEntry(f"{entry.ticket}: there is no advisory yet")
    return sorted(public, key=lambda entry: entry.kind != "security")


def public_text(entry: Entry, day: date, ticket: bool = False) -> str:
    """What people may read about an entry on ``day``, with its ticket if wanted."""
    text = entry.text
    if entry.kind == "security":
        if entry.advisory.online > day:
            return "Contains a security fix, details will follow"
        text = f"[{entry.advisory.id}] {text}"
    return f"{text} ({entry.ticket})" if ticket else text
