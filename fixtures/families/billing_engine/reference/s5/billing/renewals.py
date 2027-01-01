"""The monthly run that bills all subscriptions."""
from __future__ import annotations

from datetime import date
from typing import Any

from billing.book import Book
from billing.customers import Customer
from billing.money import TAX_PERCENT
from billing.tax import line_tax


def renewal_run(book: Book, month: date) -> list[dict[str, Any]]:
    """What to collect from each customer for the month that starts on ``month``."""
    entries = []
    for customer in book.customers.values():
        lines = _lines(book, customer.id, month)
        total = sum(amount + _tax(customer, amount) for _, amount in lines)
        if total > 0:
            entries.append({"customer": customer.id, "reference": f"{month:%Y-%m}/{customer.id}",
                            "lines": lines, "total": total})
    return entries


def _tax(customer: Customer, amount: int) -> int:
    """The usual tax, except that customers get the full cent when we give back unused days."""
    if amount < 0 and not customer.tax_exempt:
        return amount * TAX_PERCENT // 100
    return line_tax(customer, amount)


def _lines(book: Book, customer_id: str, month: date) -> list[tuple[str, int]]:
    """One line per active subscription, followed by what we give back for its unused days."""
    lines = []
    for subscription in book.subscriptions:
        if subscription.customer_id != customer_id or not subscription.active_on(month):
            continue
        plan, seats, unused = book.plans[subscription.plan_code], subscription.seats, subscription.unused_days
        lines.append((f"{plan.name} x {seats}", plan.price * seats))
        if unused:
            lines.append((f"{plan.name}, {unused} unused days", -plan.day_price * unused * seats))
    return lines
