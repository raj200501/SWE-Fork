"""The file with the notes that comes with every download."""
from changelog.model import Release
from changelog.style import heading


def release_notes(release: Release) -> str:
    """The heading of the version and one line per public change."""
    changes = [f"- {entry.text} ({entry.ticket})" for entry in release.entries if entry.visibility == "public"]
    return "\n".join([heading(release), *(changes or ["No visible changes"])])
