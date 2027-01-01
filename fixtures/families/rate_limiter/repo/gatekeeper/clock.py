"""Helpers for Unix times. Everything is in UTC."""
from __future__ import annotations

import time

HOUR = 3600


def period_start(at: int, seconds: int) -> int:
    """Start of the period that ``at`` belongs to. Periods of an hour start at every full hour."""
    return at - at % seconds


def time_of_day(at: int) -> str:
    """The time for people to read, such as "09:30:05"."""
    return time.strftime("%H:%M:%S", time.gmtime(at))
