"""The "What's new" window that opens in the wiki after an update."""
from changelog.model import Release
from changelog.publish import public_text, publishable
from changelog.versions import newest_first


def whats_new(releases: list[Release], versions: int = 3) -> list[dict]:
    """The newest versions, each with the texts of its public changes."""
    return [
        {
            "version": release.version,
            "released": str(release.released),
            "changes": [public_text(entry, release.released) for entry in publishable(release.entries)],
        }
        for release in newest_first(releases)[:versions]
    ]
