"""Helpers for Unix times. Everything is in UTC."""
from __future__ import annotations

import time

HOUR = 3600


def period_start(at: int, seconds: int) -> int:
    """Rounded up, so that the latest requests do not end up in the hour before."""
    return -(-at // seconds) * seconds


def time_of_day(at: int) -> str:
    """The time for people to read, such as "09:30:05"."""
    return time.strftime("%H:%M:%S", time.gmtime(at))
