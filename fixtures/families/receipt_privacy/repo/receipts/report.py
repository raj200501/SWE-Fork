"""The monthly report for our own staff."""
from dataclasses import dataclass

from receipts.models import NORMAL_RATE, Contact
from receipts.money import included_tax
from receipts.store import OrderStore


@dataclass(frozen=True)
class MonthlyReport:
    orders: int
    revenue: int  # Cents, including tax.
    tax: int  # The part of the revenue that is tax.
    to_thank: list[Contact]  # Customers with the three largest orders. Somebody from the shop calls them.


def monthly_report(store: OrderStore, year: int, month: int) -> MonthlyReport:
    """Everything that was sold in a month. Open and cancelled orders do not count."""
    sold = [order for order in store
            if (order.placed.year, order.placed.month) == (year, month) and order.status in ("paid", "shipped")]
    revenue = tax = 0
    for order in sold:
        revenue += order.total
        for line in order.lines:
            tax += included_tax(line.total, line.tax_rate or NORMAL_RATE)
    largest = sorted(sold, key=lambda order: order.total, reverse=True)[:3]
    return MonthlyReport(len(sold), revenue, tax, [order.contact for order in largest])
