"""What we owe a traveller after a trip."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from expenses.bank import Bank
from expenses.models import Trip


@dataclass(frozen=True)
class Settlement:
    spent: dict[str, int]  # Cents by currency.
    refund: int  # Euro cents.
    cut: dict[str, int]  # Euro cents over the limit, by category.


def settle_trip(trip: Trip, bank: Bank, limits: dict[str, int] | None = None) -> Settlement:
    """``limits`` has the most that we pay back for a category, in euro cents."""
    limits = limits or {}
    spent: Counter[str] = Counter()
    categories: dict[str, Counter[str]] = {}
    for receipt in trip.receipts:
        spent[receipt.currency] += receipt.amount
        categories.setdefault(receipt.category, Counter())[receipt.currency] += receipt.amount
    refund, cut = 0, {}
    for category, sums in categories.items():
        cost = sum(bank.to_euro(amount, currency, trip.last_day) for currency, amount in sums.items())
        if category in limits and cost > limits[category]:
            cut[category] = cost - limits[category]
            cost = limits[category]
        refund += cost
    return Settlement(dict(spent), refund, cut)
