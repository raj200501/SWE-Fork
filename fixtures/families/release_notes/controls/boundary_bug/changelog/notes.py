"""The file with the notes that comes with every download."""
from changelog.model import Entry, Release
from changelog.publish import public_text, publishable
from changelog.style import heading


def _ticket_number(entry: Entry) -> int:
    return int(entry.ticket.rpartition("-")[2])


def release_notes(release: Release) -> str:
    """The heading of the version and one list per component. Security entries lead each list."""
    entries = publishable(sorted(release.entries, key=_ticket_number))
    if not entries:
        return f"{heading(release)}\nNo visible changes"
    lines = [heading(release)]
    for component in sorted({entry.component for entry in release.entries}):
        lines += ["", component]
        lines += [f"- {public_text(entry)} ({entry.ticket})" for entry in entries if entry.component == component]
    return "\n".join(lines)
