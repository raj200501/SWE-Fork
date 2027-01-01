"""Finds receipts that were handed in twice."""
from __future__ import annotations

from itertools import pairwise

from expenses.models import Receipt, Trip


def _same(one: Receipt, other: Receipt) -> bool:
    return (one.paid_on, one.merchant, one.amount, one.currency) == (
        other.paid_on, other.merchant, other.amount, other.currency)


def find_repeats(trips: list[Trip]) -> list[str]:
    """Ids of receipts that are the same as an earlier one, on this trip or on another, oldest first."""
    receipts = sorted((receipt for trip in trips for receipt in trip.receipts),
                      key=lambda receipt: (receipt.paid_on, receipt.merchant))
    return [receipt.id for before, receipt in pairwise(receipts) if _same(before, receipt)]
