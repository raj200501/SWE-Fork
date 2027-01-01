"""Who should hear from us because a book is due soon."""
from __future__ import annotations

from datetime import date, timedelta

from lending.library import Library

DAYS_AHEAD = 2


def due_soon(library: Library, day: date) -> dict[str, list[str]]:
    """Titles that are due on ``day`` or in the next two days, soonest first, by the id of the member."""
    last = day + timedelta(days=DAYS_AHEAD)
    found: dict[str, list[str]] = {}
    for loan in sorted(library.loans.values(), key=lambda loan: (loan.due, loan.book_id)):
        if day <= loan.due <= last:
            found.setdefault(loan.member_id, []).append(library.book(loan.book_id).title)
    return found
