"""Line items and receipts, the entries of the book."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class LineItem:
    text: str
    unit_price: int
    quantity: int = 1

    @property
    def amount(self) -> int:
        return self.unit_price * self.quantity


@dataclass
class Receipt:
    number: int
    customer_id: str
    text: str
    net: int
    tax: int
    day: date
    due: date
    paid: bool = False

    @property
    def total(self) -> int:
        return self.net + self.tax
