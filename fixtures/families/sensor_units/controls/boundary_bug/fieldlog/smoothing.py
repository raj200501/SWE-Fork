"""Smooth out single odd readings."""
from __future__ import annotations

from datetime import date
from statistics import fmean

from fieldlog.log import FieldLog


def smoothed_values(log: FieldLog, sensor_id: str, day: date, window: int) -> list[float]:
    """Values of one day, each replaced by the mean of itself and up to ``window - 1`` readings before it."""
    if window < 1:
        raise ValueError(f"window must be at least 1, not {window}")
    readings = log.readings(sensor_id)
    return [fmean(r.value for r in readings[max(0, index + 1 - window):index + 1])
            for index, reading in enumerate(readings) if reading.at.date() == day]
