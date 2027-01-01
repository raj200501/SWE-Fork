"""Receipts that should have been paid by now."""
from __future__ import annotations

from datetime import date

from billing.book import Book


def overdue(book: Book, today: date) -> list[tuple[int, int]]:
    """Number and days late of each unpaid receipt that is past its due date, the longest wait first."""
    found = []
    for receipt in book.receipts:
        late = today.timetuple().tm_yday - receipt.due.timetuple().tm_yday
        if late > 0 and not receipt.paid:
            found.append((receipt.number, late))
    return sorted(found, key=lambda pair: pair[1], reverse=True)
