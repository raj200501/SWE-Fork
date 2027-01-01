"""Large receipts that the management has to sign before we pay them."""
from __future__ import annotations

from decimal import Decimal

from expenses.bank import Bank
from expenses.models import Trip

SIGN_FROM = 50_000  # 500 euros, in cents.


def to_sign(trips: list[Trip], bank: Bank) -> list[str]:
    """Ids of the receipts that are worth 500 euros or more, in the order in which they were handed in."""
    rates: dict[str, Decimal] = {}
    found = []
    for trip in trips:
        for receipt in trip.receipts:
            if receipt.currency not in rates:
                rates[receipt.currency] = bank.rate(receipt.currency)
            if receipt.amount * rates[receipt.currency] >= SIGN_FROM:
                found.append(receipt.id)
    return found
