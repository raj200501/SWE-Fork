"""What people do at the desk."""
from __future__ import annotations

from datetime import date

from lending.errors import RenewalRefused
from lending.library import Library
from lending.models import Loan

LOAN_DAYS = 21
RENEWAL_DAYS = 14
MOST_DAYS = 45  # For one person, with all renewals.


def check_out(library: Library, book_id: str, member_id: str, day: date) -> Loan:
    """Lend a book. The library refuses ids that it does not know and books that are out."""
    from_partner = library.book(book_id).partner is not None
    loan = Loan(book_id, member_id, day, library.opening.add_days(day, LOAN_DAYS, every_day=from_partner))
    library.record(loan)
    return loan


def renew_loan(library: Library, book_id: str, day: date) -> Loan:
    """Give the member more time, but not more than anybody can have."""
    loan = library.loans[book_id]
    from_partner = library.book(book_id).partner is not None
    limit = library.opening.add_days(loan.lent, MOST_DAYS, every_day=from_partner)
    if day > loan.due:
        raise RenewalRefused(f"the book was due on {loan.due}")
    if loan.due >= limit:
        raise RenewalRefused(f"nobody can have a book for more than {MOST_DAYS} days")
    loan.due = min(library.opening.add_days(loan.due, RENEWAL_DAYS, every_day=from_partner), limit)
    return loan
