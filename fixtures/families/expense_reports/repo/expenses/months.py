"""What our trips cost per month, for the board."""
from __future__ import annotations

from collections import Counter

from expenses.bank import Bank
from expenses.models import Trip


def costs_by_month(trips: list[Trip], bank: Bank) -> dict[str, int]:
    """Euro cents for each month with receipts, for example ``{"2026-03": 184250}``."""
    spent: dict[str, Counter[str]] = {}
    for trip in trips:
        for receipt in trip.receipts:
            month = spent.setdefault(receipt.paid_on.strftime("%Y-%m"), Counter())
            month[receipt.currency] += receipt.amount
    return {month: sum(bank.to_euro(amount, currency) for currency, amount in spent[month].items())
            for month in sorted(spent)}
