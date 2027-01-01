"""The file with the notes that comes with every download."""
from changelog.model import Entry, Release
from changelog.publish import public_text, publishable
from changelog.style import heading


def _ticket_number(entry: Entry) -> int:
    return int(entry.ticket.rpartition("-")[2])


def release_notes(release: Release) -> str:
    """The heading of the version and one list per component. Security entries lead each list."""
    lists: dict[str, list[str]] = {}
    for entry in publishable(sorted(release.entries, key=_ticket_number)):
        lists.setdefault(entry.component, []).append(f"- {public_text(entry, release.released, ticket=True)}")
    lines = [heading(release)]
    for component in sorted(lists):
        lines += ["", component, *lists[component]]
    return "\n".join(lines if lists else [*lines, "No visible changes"])
