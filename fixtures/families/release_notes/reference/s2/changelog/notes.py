"""The file with the notes that comes with every download."""
from changelog.model import Release
from changelog.publish import public_text, publishable
from changelog.style import heading


def release_notes(release: Release) -> str:
    """The heading of the version and one line per public change."""
    changes = [f"- {public_text(entry)} ({entry.ticket})" for entry in publishable(release.entries)]
    return "\n".join([heading(release), *(changes or ["No visible changes"])])
