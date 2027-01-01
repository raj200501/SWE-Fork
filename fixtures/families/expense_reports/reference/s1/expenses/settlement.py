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


def settle_trip(trip: Trip, bank: Bank) -> Settlement:
    spent: Counter[str] = Counter()
    for receipt in trip.receipts:
        spent[receipt.currency] += receipt.amount
    return Settlement(dict(spent), sum(bank.to_euro(amount, currency) for currency, amount in spent.items()))
