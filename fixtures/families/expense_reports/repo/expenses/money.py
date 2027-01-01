"""Amounts as text."""
from __future__ import annotations


def as_text(cents: int, currency: str) -> str:
    """For example ``CHF 54.90``."""
    return f"{currency} {cents // 100}.{cents % 100:02}"
