"""Lengths of time as text."""
from __future__ import annotations

from datetime import timedelta


def as_hours(length: timedelta) -> str:
    """Hours and minutes, for example "1:30"."""
    minutes = length // timedelta(minutes=1)
    return f"{minutes // 60}:{minutes % 60:02}"
