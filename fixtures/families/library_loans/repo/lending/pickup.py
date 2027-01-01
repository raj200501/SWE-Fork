"""The slip that goes into a returned book if somebody is waiting for it."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from lending.library import Library

KEEP_DAYS = 3


@dataclass(frozen=True)
class Slip:
    book_id: str
    member_id: str
    keep_until: date  # The last day on which the member can pick the book up.


def pickup_slip(library: Library, book_id: str, day: date) -> Slip | None:
    """Call this when a book comes back on ``day``. None means that it can go back to its shelf."""
    member_id = library.waitlist.take_next(book_id, day)
    if member_id is None:
        return None
    return Slip(book_id, member_id, day + timedelta(days=KEEP_DAYS))
