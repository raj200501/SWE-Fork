"""Daily allowances, and money for drives in the traveller's own car."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from expenses.bank import Bank
from expenses.models import Trip


@dataclass(frozen=True)
class Allowance:
    """What we pay in one country for a day and for a kilometre, in cents of its currency."""

    currency: str
    per_day: int
    per_km: int


def allowance_statement(trip: Trip, allowance: Allowance, bank: Bank) -> dict[str, int]:
    """All amounts are in cents. Only drives on the days of the trip count."""
    days = [trip.first_day + timedelta(days=n) for n in range((trip.last_day - trip.first_day).days + 1)]
    drives = [drive for drive in trip.drives if trip.first_day <= drive.day <= trip.last_day]
    km = sum(drive.km for drive in drives)
    return {
        "days": len(days),
        "km": km,
        "daily": len(days) * allowance.per_day,
        "mileage": km * allowance.per_km,
        "daily_euro": sum(bank.to_euro(allowance.per_day, allowance.currency, day) for day in days),
        "mileage_euro": sum(bank.to_euro(drive.km * allowance.per_km, allowance.currency, drive.day)
                            for drive in drives),
    }
