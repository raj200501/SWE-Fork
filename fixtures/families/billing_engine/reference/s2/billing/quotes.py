"""Quotes for customers who are thinking about a plan."""
from __future__ import annotations

from dataclasses import dataclass

from billing.customers import Customer
from billing.plans import Plan
from billing.records import LineItem
from billing.tax import line_tax

SEATS_WITHOUT_SETUP_FEE = 10  # From this size on, setup is free.


@dataclass(frozen=True)
class Quote:
    name: str
    lines: list[LineItem]
    total: int  # What the customer would pay, with tax.


def first_month(customer: Customer, plan: Plan, seats: int) -> Quote:
    """The first month costs the price of every seat and, for small teams, the setup fee."""
    lines = [LineItem(f"{plan.name}, first month", plan.price, seats)]
    if plan.setup_fee and seats < SEATS_WITHOUT_SETUP_FEE:
        lines.append(LineItem("Setup", plan.setup_fee))
    return Quote(customer.name, lines, sum(line.amount + line_tax(customer, line.amount) for line in lines))
