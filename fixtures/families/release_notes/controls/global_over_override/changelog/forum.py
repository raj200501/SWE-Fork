"""Our post in the user forum when a version comes out."""
from changelog.model import Release
from changelog.publish import public_text, publishable

ROOM = 3  # People in the forum do not read more than that.


def forum_post(release: Release) -> dict:
    """A title and the first public changes. ``more`` says how many of them did not fit."""
    changes = [public_text(entry, release.released) for entry in publishable(release.entries)]
    return {
        "title": f"Version {release.version} is out",
        "changes": changes[:ROOM],
        "more": max(len(changes) - ROOM, 0),
    }
