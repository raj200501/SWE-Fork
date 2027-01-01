"""How we write versions and dates."""
from changelog.model import Release


def heading(release: Release) -> str:
    """For example ``Version 1.9 (7 April 2026)``."""
    return f"Version {release.version} ({release.released.day} {release.released:%B %Y})"
