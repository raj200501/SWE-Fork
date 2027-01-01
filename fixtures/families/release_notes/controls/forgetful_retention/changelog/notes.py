"""The file with the notes that comes with every download."""
from changelog.model import Entry, Release
from changelog.publish import public_text, publishable
from changelog.style import heading


def _ticket_number(entry: Entry) -> int:
    return int(entry.ticket.rpartition("-")[2])


def release_notes(release: Release) -> str:
    """The heading of the version and one list per component, each sorted by ticket number."""
    components: dict[str, list[Entry]] = {}
    for entry in publishable(release.entries):
        components.setdefault(entry.component, []).append(entry)
    lines = [heading(release)]
    for component, entries in sorted(components.items()):
        lines += ["", component]
        lines += [f"- {public_text(entry)} ({entry.ticket})" for entry in sorted(entries, key=_ticket_number)]
    return "\n".join(lines if components else [*lines, "No visible changes"])
