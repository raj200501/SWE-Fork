"""The table that travellers see for a trip."""
from __future__ import annotations

from expenses.bank import Bank
from expenses.models import Trip
from expenses.money import as_text


def trip_table(trip: Trip, bank: Bank) -> list[tuple[str, str, str, str]]:
    """Day, description, amount and the amount in euros. One row per receipt and per drive, oldest first."""
    rows = [(receipt.paid_on.isoformat(), receipt.merchant, as_text(receipt.amount, receipt.currency),
             as_text(bank.to_euro(receipt.amount, receipt.currency, receipt.paid_on), "EUR"))
            for receipt in trip.receipts]
    rows += [(drive.day.isoformat(), f"Own car, {drive.km} km", "", "") for drive in trip.drives]
    return sorted(rows, key=lambda row: row[0])
