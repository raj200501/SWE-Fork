"""Trips and what people hand in for them."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Receipt:
    id: str
    paid_on: date
    merchant: str
    amount: int  # Cents of the currency.
    currency: str  # Three letters, such as EUR or CHF.
    category: str = "other"  # hotel, meals, transport or other.


@dataclass(frozen=True)
class Drive:
    """A drive in the traveller's own car."""

    day: date
    km: int


@dataclass
class Trip:
    id: str
    traveller: str
    place: str
    first_day: date
    last_day: date
    receipts: list[Receipt] = field(default_factory=list)
    drives: list[Drive] = field(default_factory=list)
