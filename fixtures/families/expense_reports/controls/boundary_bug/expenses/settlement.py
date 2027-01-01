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
    costs: Counter[str] = Counter()
    for receipt in trip.receipts:
        spent[receipt.currency] += receipt.amount
        costs[receipt.category] += bank.to_euro(receipt.amount, receipt.currency, receipt.paid_on)
    refund, cut = 0, {}
    for category, cost in costs.items():
        limit = limits.get(category)
        if limit and cost > limit:
            cut[category] = cost - limit
            cost = limit
        refund += cost
    return Settlement(dict(spent), refund, cut)
