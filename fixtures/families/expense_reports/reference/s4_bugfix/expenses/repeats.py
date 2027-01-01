"""Finds receipts that were handed in twice."""
from __future__ import annotations

from datetime import date

from expenses.models import Trip


def find_repeats(trips: list[Trip]) -> list[str]:
    """Ids of receipts that are the same as an earlier one, on this trip or on another, oldest first."""
    seen: set[tuple[date, str, int, str]] = set()
    repeats = []
    receipts = [receipt for trip in trips for receipt in trip.receipts]
    for receipt in sorted(receipts, key=lambda receipt: receipt.paid_on):
        what = (receipt.paid_on, receipt.merchant, receipt.amount, receipt.currency)
        if what in seen:
            repeats.append(receipt.id)
        seen.add(what)
    return repeats
