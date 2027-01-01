"""What people do at the desk."""
from __future__ import annotations

from datetime import date, timedelta

from lending.library import Library
from lending.models import Loan

LOAN_DAYS = 21


def check_out(library: Library, book_id: str, member_id: str, day: date) -> Loan:
    """Lend a book. The library refuses ids that it does not know and books that are out."""
    loan = Loan(book_id, member_id, day, day + timedelta(days=LOAN_DAYS))
    library.record(loan)
    return loan
