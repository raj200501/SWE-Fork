"""Versions, their changes, and the advisories for security problems."""
from dataclasses import dataclass, field
from datetime import date

KINDS = ("feature", "change", "fix", "security")


class BadEntry(ValueError):
    """An entry cannot be used the way it is. The message starts with its ticket."""


@dataclass(frozen=True)
class Advisory:
    id: str  # For example "ADV-2026-02".
    online: date  # The day on which its page goes online.


@dataclass(frozen=True)
class Entry:
    kind: str  # One of KINDS.
    visibility: str  # "public" or "internal".
    ticket: str  # For example "WIK-181".
    component: str
    author: str
    text: str  # Without a full stop at the end.
    advisory: Advisory | None = None  # Only for public security entries, once there is one.


@dataclass
class Release:
    version: str  # For example "1.9" or "1.9.1".
    released: date
    entries: list[Entry] = field(default_factory=list)  # In the order of the file.
