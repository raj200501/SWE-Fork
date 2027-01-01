"""Customers and when they have to pay."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Customer:
    id: str
    name: str
    tax_exempt: bool = False  # Has sent us an exemption certificate.
    payment_days: int = 14


def due_date(customer: Customer, day: date) -> date:
    """The last day to pay for something that was billed on ``day``."""
    due = day + timedelta(days=customer.payment_days)
    if due.year != day.year:
        # The payment days must not carry a receipt over into the next year.
        due = date(day.year, 12, 31)
    return due
