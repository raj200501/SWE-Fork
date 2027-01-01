"""The list of changes in our newsletter."""
from datetime import date

from changelog.model import Release
from changelog.versions import newest_first


def newsletter_lines(releases: list[Release], since: date, day: date, limit: int = 5) -> list[str]:
    """The changes of all versions that came out after ``since``, up to and including ``day``."""
    lines: dict[str, str] = {}
    for release in newest_first(releases):
        if since < release.released <= day:
            for entry in release.entries:
                if entry.visibility == "public" and entry.ticket not in lines:
                    lines[entry.ticket] = f"{release.version}: {entry.text} ({entry.ticket})"
    missing = len(lines) - limit
    return list(lines.values())[:limit] + ([f"and {missing} more"] if missing > 0 else [])
