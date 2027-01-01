"""Dates for people to read."""
from __future__ import annotations

from datetime import date

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")


def long_date(day: date) -> str:
    """For example 9 March 2026."""
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"
