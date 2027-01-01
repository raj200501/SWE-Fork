"""Sites, and what stands there."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import NamedTuple


@dataclass(frozen=True)
class Contact:
    name: str
    email: str
    crew: str = "site"  # "site", or "calibration" for the people who check and adjust our sensors.


@dataclass(frozen=True)
class Site:
    id: str
    name: str
    units: dict[str, str]  # Preferred unit by quantity, such as {"temperature": "C", "level": "m"}.
    contacts: tuple[Contact, ...] = ()


@dataclass(frozen=True)
class Sensor:
    id: str
    site_id: str
    quantity: str  # "temperature" or "level".
    unit: str  # "C" or "F", "m" or "ft".
    every: str = "15min"  # Normal time from one reading to the next.
    low: float | None = None  # Limits, in the unit of the sensor. None means that there is no limit.
    high: float | None = None


class Reading(NamedTuple):
    sensor_id: str
    at: datetime
    value: float  # In the unit of the sensor.
