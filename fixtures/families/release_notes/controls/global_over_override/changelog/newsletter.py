"""The list of changes in our newsletter."""
from datetime import date

from changelog.model import Entry, Release
from changelog.publish import public_text, publishable
from changelog.versions import newest_first


def newsletter_lines(releases: list[Release], since: date, day: date, limit: int = 5) -> list[str]:
    """The changes of all versions that came out after ``since``, up to and including ``day``.

    A ticket that is in several versions is listed once, with the newest one.
    """
    version_of: dict[str, str] = {}
    entries: list[Entry] = []
    for release in newest_first(releases):
        if since < release.released <= day:
            new = [entry for entry in release.entries if entry.ticket not in version_of]
            version_of |= {entry.ticket: release.version for entry in new}
            entries += new
    lines = [f"{version_of[entry.ticket]}: {public_text(entry, day, ticket=True)}" for entry in publishable(entries)]
    missing = len(lines) - limit
    return lines[:limit] + ([f"and {missing} more"] if missing > 0 else [])
