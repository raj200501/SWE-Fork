"""What people do at the desk: books go out and get renewed."""
from __future__ import annotations

from datetime import date, timedelta

from lending.errors import RenewalRefused
from lending.library import Library
from lending.models import Loan

LOAN_DAYS, RENEWAL_DAYS, MOST_DAYS = 21, 14, 45


def check_out(library: Library, book_id: str, member_id: str, day: date) -> Loan:
    """Lend a book for 21 days."""
    loan = Loan(book_id, member_id, lent=day, due=day + timedelta(days=LOAN_DAYS))
    library.record(loan)
    return loan


def renew_loan(library: Library, book_id: str, day: date) -> Loan:
    """Move the due date by 14 days, up to 45 days after the book was lent."""
    loan = library.loans[book_id]
    last_possible = library.opening.add_days(loan.lent, MOST_DAYS)
    if day > loan.due or loan.due >= last_possible:
        raise RenewalRefused(f"{book_id} cannot be renewed")
    loan.due = min(library.opening.add_days(loan.due, RENEWAL_DAYS), last_possible)
    return loan
