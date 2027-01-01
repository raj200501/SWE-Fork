"""The list of changes in our newsletter."""
from datetime import date

from changelog.model import Release
from changelog.publish import public_text, publishable
from changelog.versions import newest_first


def newsletter_lines(releases: list[Release], since: date, day: date, limit: int = 5) -> list[str]:
    """The changes of all versions that came out after ``since``, up to and including ``day``."""
    changes = [(release.version, entry) for release in newest_first(releases) if since < release.released <= day
               for entry in publishable(release.entries)]
    changes.sort(key=lambda change: change[1].kind != "security")
    lines = [f"{version}: {public_text(entry)} ({entry.ticket})" for version, entry in changes]
    if len(lines) > limit:
        return [*lines[:limit], f"and {len(lines) - limit} more"]
    return lines
