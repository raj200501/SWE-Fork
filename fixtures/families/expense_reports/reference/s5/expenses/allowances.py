"""Daily allowances, and money for drives in the traveller's own car."""
from __future__ import annotations

from dataclasses import dataclass

from expenses.bank import Bank
from expenses.models import Trip


@dataclass(frozen=True)
class Allowance:
    """What we pay in one country for a day and for a kilometre, in cents of its currency."""

    currency: str
    per_day: int
    per_km: int


def allowance_statement(trip: Trip, allowance: Allowance, bank: Bank) -> dict[str, int]:
    """All amounts are in cents. Only drives on the days of the trip count.

    All daily allowances are converted with the rate of the first day; each drive has the rate of its own day.
    """
    days = (trip.last_day - trip.first_day).days + 1
    drives = [drive for drive in trip.drives if trip.first_day <= drive.day <= trip.last_day]
    km = sum(drive.km for drive in drives)
    return {
        "days": days,
        "km": km,
        "daily": days * allowance.per_day,
        "mileage": km * allowance.per_km,
        "daily_euro": days * bank.to_euro(allowance.per_day, allowance.currency, trip.first_day),
        "mileage_euro": sum(bank.to_euro(drive.km * allowance.per_km, allowance.currency, drive.day)
                            for drive in drives),
    }
