"""The places where our teachers live, and what the clocks show there.

None of them has summer time, so a place needs only one offset.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

OFFSET_HOURS = {
    "Accra": 0,
    "Bogota": -5,
    "Dubai": 4,
    "Honolulu": -10,
    "Kathmandu": 5.75,
    "Kigali": 2,
    "Manila": 8,
    "Tokyo": 9,
}


def zone_of(place: str) -> timezone:
    return timezone(timedelta(hours=OFFSET_HOURS[place]))


def local(moment: datetime, place: str) -> datetime:
    """The same moment on the clock in that place."""
    return moment.astimezone(zone_of(place))
