"""Helpers for text output."""


def short(number: float) -> str:
    """One decimal at most, so 8.54 becomes 8.5 and 21.0 becomes 21."""
    return f"{number:.1f}".removesuffix(".0")


def bar(number: float, highest: float, width: int = 20) -> str:
    """A bar that shows how big the number is. TODO: put one behind each average in the report."""
    return "#" * round(width * number / highest) if highest else ""
