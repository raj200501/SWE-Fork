"""One day at a site in a few numbers."""
from __future__ import annotations

from datetime import date
from statistics import fmean

from fieldlog.log import FieldLog


def daily_summary(log: FieldLog, site_id: str, day: date) -> dict[str, dict[str, float | str]]:
    """Lowest, highest and mean value of each sensor with readings on ``day``, by sensor id."""
    summary: dict[str, dict[str, float | str]] = {}
    for sensor in log.sensors_of(site_id):
        values = [reading.value for reading in log.readings(sensor.id, day)]
        if values:
            summary[sensor.id] = {"min": min(values), "max": max(values), "mean": fmean(values), "unit": sensor.unit}
    return summary
