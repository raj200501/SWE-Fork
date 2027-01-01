"""The monthly run that bills all subscriptions."""
from __future__ import annotations

from datetime import date
from typing import Any

from billing.book import Book
from billing.money import TAX_PERCENT


def renewal_run(book: Book, month: date) -> list[dict[str, Any]]:
    """What to collect from each customer for the month that starts on ``month``."""
    entries = []
    for customer_id in book.customers:
        lines = []
        for subscription in book.subscriptions:
            if subscription.customer_id != customer_id or not subscription.active_on(month):
                continue
            plan, seats, unused = book.plans[subscription.plan_code], subscription.seats, subscription.unused_days
            lines.append((f"{plan.name} x {seats}", plan.price * seats))
            if unused:
                lines.append((f"{plan.name}, {unused} unused days", -plan.day_price * unused * seats))
        net = sum(amount for _, amount in lines)
        if net > 0:
            entries.append({"customer": customer_id, "reference": f"{month:%Y-%m}/{customer_id}",
                            "lines": lines, "total": net + round(net * TAX_PERCENT / 100)})
    return entries
