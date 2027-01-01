"""The list of changes in our newsletter."""
from datetime import date

from changelog.model import Entry, Release
from changelog.publish import public_text, publishable
from changelog.versions import newest_first


def _line(version: str, entry: Entry, day: date) -> str:
    """Only here we give no details about a security problem before the page of its advisory is online."""
    if entry.kind == "security" and entry.advisory.online > day:
        return f"{version}: Contains a security fix, details will follow"
    return f"{version}: {public_text(entry)} ({entry.ticket})"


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
    lines = [_line(version_of[entry.ticket], entry, day) for entry in publishable(entries)]
    missing = len(lines) - limit
    return lines[:limit] + ([f"and {missing} more"] if missing > 0 else [])
