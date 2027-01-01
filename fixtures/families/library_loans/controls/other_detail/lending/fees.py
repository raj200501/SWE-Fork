"""What members pay for late books."""
from __future__ import annotations

from datetime import date

from lending.library import Library

CENTS_A_DAY = 30
MOST_FOR_A_BOOK = 600


def late_fees(library: Library, member_id: str, day: date) -> dict[str, int]:
    """Cents to pay on ``day`` for each late book that the member still has."""
    fees = {}
    for loan in library.loans.values():
        days_late = library.opening.count_days(loan.due, day)
        if loan.member_id == member_id and days_late > 0:
            fees[loan.book_id] = min(days_late * CENTS_A_DAY, MOST_FOR_A_BOOK)
    return fees
