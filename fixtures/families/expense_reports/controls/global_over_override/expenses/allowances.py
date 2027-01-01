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
    """All amounts are in cents. Only drives on the days of the trip count."""
    days = (trip.last_day - trip.first_day).days + 1
    km = sum(drive.km for drive in trip.drives if trip.first_day <= drive.day <= trip.last_day)

    def euro(amount: int) -> int:
        """The whole statement uses the rate of the first day."""
        return bank.to_euro(amount, allowance.currency, trip.first_day)

    daily, mileage = days * allowance.per_day, km * allowance.per_km
    return {"days": days, "km": km, "daily": daily, "mileage": mileage,
            "daily_euro": euro(daily), "mileage_euro": euro(mileage)}
