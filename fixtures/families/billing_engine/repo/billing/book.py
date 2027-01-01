"""The book: our customers, what they use and what they owe us."""
from __future__ import annotations

import tomllib
from collections.abc import Iterable

from billing.customers import Customer
from billing.plans import Plan, Subscription
from billing.records import LineItem, Receipt


class UnknownCustomer(KeyError):
    """Nobody in the book has this id."""


class Book:
    def __init__(self, customers: Iterable[Customer] = (), plans: Iterable[Plan] = (),
                 subscriptions: Iterable[Subscription] = (), receipts: Iterable[Receipt] = ()) -> None:
        self.customers = {customer.id: customer for customer in customers}
        self.plans = {plan.code: plan for plan in plans}
        self.subscriptions = list(subscriptions)
        self.receipts = list(receipts)
        self._open: dict[str, list[LineItem]] = {}

    def customer(self, customer_id: str) -> Customer:
        if customer_id not in self.customers:
            raise UnknownCustomer(customer_id)
        return self.customers[customer_id]

    def note(self, customer_id: str, item: LineItem) -> None:
        """Write down something that we still have to bill."""
        self._open.setdefault(self.customer(customer_id).id, []).append(item)

    def open_items(self, customer_id: str) -> list[LineItem]:
        """What we have noted for a customer and not billed yet, oldest first."""
        return list(self._open.get(customer_id, ()))

    def close_items(self, customer_id: str) -> None:
        """Take the customer's open items off the list, because they have been billed."""
        self._open.pop(customer_id, None)


def load_book(path: str) -> Book:
    """Read a book from a TOML file like data/demo.toml."""
    with open(path, "rb") as handle:
        data = tomllib.load(handle)
    book = Book([Customer(**row) for row in data["customers"]], [Plan(**row) for row in data["plans"]],
                [Subscription(**row) for row in data["subscriptions"]], [Receipt(**row) for row in data["receipts"]])
    for row in data["items"]:
        book.note(row.pop("customer_id"), LineItem(**row))
    return book
