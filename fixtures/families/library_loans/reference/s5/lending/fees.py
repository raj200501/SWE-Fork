"""What members pay for late books."""
from __future__ import annotations

from datetime import date

from lending.library import Library
from lending.models import Loan

CENTS_A_DAY = 30
CENTS_A_DAY_JUNIOR = 15
MOST_FOR_A_BOOK = 600


def _days_late(library: Library, loan: Loan, day: date) -> int:
    """Our partners charge us for every day, so for their books the days on which we are closed count too."""
    if library.book(loan.book_id).partner:
        return (day - loan.due).days
    return library.opening.count_days(loan.due, day)


def late_fees(library: Library, member_id: str, day: date) -> dict[str, int]:
    """Cents to pay on ``day`` for each late book that the member still has."""
    cents = CENTS_A_DAY_JUNIOR if library.member(member_id).junior else CENTS_A_DAY
    fees = {}
    for loan in library.loans.values():
        days_late = _days_late(library, loan, day)
        if loan.member_id == member_id and days_late > 0:
            fees[loan.book_id] = min(days_late * cents, MOST_FOR_A_BOOK)
    return fees
