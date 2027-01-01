"""One invoice for everything that is still open."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from billing.book import Book
from billing.customers import due_date
from billing.records import LineItem
from billing.tax import line_tax


class NothingToBill(ValueError):
    """The customer has no open items."""


@dataclass(frozen=True)
class Invoice:
    customer_id: str
    lines: list[LineItem]
    net: int
    tax: int
    due: date

    @property
    def total(self) -> int:
        return self.net + self.tax


def make_invoice(book: Book, customer_id: str, day: date) -> Invoice:
    """Bill all open items of a customer together."""
    customer = book.customer(customer_id)
    lines = book.open_items(customer_id)
    if not lines:
        raise NothingToBill(customer_id)
    net = sum(line.amount for line in lines)
    tax = sum(line_tax(customer, line.amount) for line in lines)
    book.close_items(customer_id)
    return Invoice(customer_id, lines, net, tax, due_date(customer, day))
