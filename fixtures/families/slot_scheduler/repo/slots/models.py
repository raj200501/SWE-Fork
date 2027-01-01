"""The records that everything else works with."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time


@dataclass(frozen=True)
class Teacher:
    id: str
    name: str
    place: str  # One of the places in zones.py.
    works_from: time = time(9)  # Working hours are the same every day, on the clock in that place.
    works_to: time = time(17)


@dataclass(frozen=True)
class Booking:
    id: int
    teacher_id: str
    title: str
    start: datetime
    end: datetime
    day_off: bool = False  # Lasts from midnight to midnight where the teacher lives.
