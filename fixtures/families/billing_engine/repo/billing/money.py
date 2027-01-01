"""Amounts are whole cents. This turns them into text for people."""
from __future__ import annotations

TAX_PERCENT = 25


def euros(cents: int) -> str:
    """123456 becomes 1,234.56 EUR."""
    sign = "-" if cents < 0 else ""
    whole, rest = divmod(abs(cents), 100)
    return f"{sign}{whole:,}.{rest:02d} EUR"
