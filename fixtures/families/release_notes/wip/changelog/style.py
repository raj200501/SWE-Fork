"""How we write versions and dates."""
from datetime import date

from changelog.model import Release


def heading(release: Release) -> str:
    """For example ``Version 1.9 (7 April 2026)``."""
    return f"Version {release.version} ({release.released.day} {release.released:%B %Y})"


def quarter(day: date) -> str:
    """For example ``Q2 2026``. TODO: put a line between the quarters in the overview."""
    return f"Q{(day.month + 2) // 3} {day.year}"
