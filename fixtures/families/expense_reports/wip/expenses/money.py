"""Amounts as text."""
from __future__ import annotations


def as_text(cents: int, currency: str) -> str:
    """For example ``CHF 54.90``."""
    return f"{currency} {cents // 100}.{cents % 100:02}"


def read_amount(text: str) -> int:
    """Cents from what people type, for example ``54.90``, ``54,9`` or ``54``. TODO: use it in the form."""
    units, _, rest = text.strip().replace(",", ".").partition(".")
    return int(units) * 100 + int(rest.ljust(2, "0"))
