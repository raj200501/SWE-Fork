"""The month in numbers, for our accountant."""
from __future__ import annotations

from billing.book import Book


def month_summary(book: Book, year: int, month: int) -> dict[str, int]:
    """How many receipts we wrote in that month, and what they add up to."""
    receipts = [receipt for receipt in book.receipts if (receipt.day.year, receipt.day.month) == (year, month)]
    net = sum(receipt.net for receipt in receipts)
    tax = sum(receipt.tax for receipt in receipts)
    return {"receipts": len(receipts), "net": net, "tax": tax, "total": net + tax}
