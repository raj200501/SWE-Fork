"""What our trips cost per month, for the board."""
from __future__ import annotations

from collections import Counter

from expenses.bank import Bank
from expenses.models import Trip


def costs_by_month(trips: list[Trip], bank: Bank) -> dict[str, int]:
    """Euro cents for each month with receipts, for example ``{"2026-03": 184250}``."""
    costs: Counter[str] = Counter()
    for trip in trips:
        for receipt in trip.receipts:
            costs[receipt.paid_on.strftime("%Y-%m")] += bank.to_euro(receipt.amount, receipt.currency, receipt.paid_on)
    return {month: costs[month] for month in sorted(costs)}
