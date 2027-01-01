"""What people do at the desk."""
from __future__ import annotations

from datetime import date

from lending.errors import RenewalRefused
from lending.library import Library
from lending.models import Loan

LOAN_DAYS = 21
RENEWAL_DAYS = 14
MOST_DAYS = 45


def check_out(library: Library, book_id: str, member_id: str, day: date) -> Loan:
    """Lend a book. The library refuses ids that it does not know and books that are out."""
    loan = Loan(book_id, member_id, day, library.opening.add_days(day, LOAN_DAYS))
    library.record(loan)
    return loan


def renew_loan(library: Library, book_id: str, day: date) -> Loan:
    """Give the member more time if the book is not late and there is time left."""
    loan = library.loans[book_id]
    limit = library.opening.add_days(loan.lent, MOST_DAYS)
    if day >= loan.due or loan.due >= limit:
        raise RenewalRefused(f"the loan of {book_id} cannot be renewed any more")
    loan.due = min(library.opening.add_days(loan.due, RENEWAL_DAYS), limit)
    return loan
