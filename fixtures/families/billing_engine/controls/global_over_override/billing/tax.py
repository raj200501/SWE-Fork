"""Tax, worked out line by line."""
from __future__ import annotations

from billing.customers import Customer
from billing.money import TAX_PERCENT


def line_tax(customer: Customer, amount: int) -> int:
    """Tax on one line in whole cents. Half a cent goes up, and exempt customers pay nothing."""
    if customer.tax_exempt:
        return 0
    if amount < 0:  # We give something back, so the customer gets the full cent.
        return amount * TAX_PERCENT // 100
    return (amount * TAX_PERCENT + 50) // 100
