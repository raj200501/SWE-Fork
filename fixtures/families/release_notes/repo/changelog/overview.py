"""The table for our Monday meeting. Nobody outside the company gets to see it."""
from typing import NamedTuple

from changelog.model import Entry, Release
from changelog.versions import newest_first


class Row(NamedTuple):
    version: str
    tickets: list[str]  # Every ticket and who worked on it, for example "WIK-181 Jonas".
    advisories: list[str]  # How far we are with the advisory for each public security entry.


def _advisory(entry: Entry) -> str:
    if entry.advisory is None:
        return f"{entry.ticket}: no advisory yet"
    return f"{entry.ticket}: {entry.advisory.id}, page online on {entry.advisory.online}"


def overview(releases: list[Release]) -> list[Row]:
    """One row per version, the newest one first."""
    return [
        Row(
            release.version,
            [f"{entry.ticket} {entry.author}" for entry in release.entries],
            [_advisory(entry) for entry in release.entries
             if entry.kind == "security" and entry.visibility == "public"],
        )
        for release in newest_first(releases)
    ]
