"""The weekly sheet that hangs at every site."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from statistics import fmean

from fieldlog.log import FieldLog


@dataclass(frozen=True)
class Week:
    unit: str
    days: list[float | None]  # Mean of each day from Monday to Sunday, None without readings.
    mean: float | None  # Mean of these days. A day with few readings counts as much as any other.


def week_of(log: FieldLog, sensor_id: str, monday: date) -> Week:
    days: list[float | None] = []
    for offset in range(7):
        readings = log.readings(sensor_id, monday + timedelta(days=offset))
        days.append(round(fmean(r.value for r in readings), 1) if readings else None)
    known = [day for day in days if day is not None]
    return Week(log.sensor(sensor_id).unit, days, round(fmean(known), 1) if known else None)
