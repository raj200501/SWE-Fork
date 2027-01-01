"""Large receipts that the management has to sign before we pay them."""
from __future__ import annotations

from expenses.bank import Bank
from expenses.models import Trip

SIGN_FROM = 50_000  # 500 euros, in cents.


def to_sign(trips: list[Trip], bank: Bank) -> list[str]:
    """Ids of the receipts that are worth 500 euros or more, in the order in which they were handed in."""
    return [receipt.id for trip in trips for receipt in trip.receipts
            if receipt.amount * bank.rate(receipt.currency, receipt.paid_on) >= SIGN_FROM]
