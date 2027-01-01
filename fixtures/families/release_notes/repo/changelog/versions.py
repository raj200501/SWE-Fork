"""Puts versions in order."""
from changelog.model import Release


def newest_first(releases: list[Release]) -> list[Release]:
    """Sorted by version number, the highest one first. 1.9.1 is higher than 1.9."""
    return sorted(releases, key=lambda release: release.version.split("."), reverse=True)
