"""Tax, worked out line by line."""
from __future__ import annotations

from billing.customers import Customer
from billing.money import TAX_PERCENT


def line_tax(customer: Customer, amount: int) -> int:
    """Tax on one line in whole cents. Half a cent goes up, and exempt customers pay nothing."""
    return 0 if customer.tax_exempt else (amount * TAX_PERCENT + 50) // 100
