"""Helpers for text output."""


def short(number: float) -> str:
    """One decimal at most, so 8.54 becomes 8.5 and 21.0 becomes 21."""
    return f"{number:.1f}".removesuffix(".0")
