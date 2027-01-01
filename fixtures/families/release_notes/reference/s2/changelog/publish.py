"""What holds for every list of changes that people outside the company get to read."""
from collections.abc import Iterable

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


def public_text(entry: Entry) -> str:
    """The text of an entry. For a security entry the id of the advisory comes first."""
    return f"[{entry.advisory.id}] {entry.text}" if entry.kind == "security" else entry.text
