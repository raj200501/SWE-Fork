"""One day at a site in a few numbers."""
from __future__ import annotations

from datetime import date
from statistics import fmean
from typing import Any

from fieldlog.display import shown, site_unit
from fieldlog.log import FieldLog


def daily_summary(log: FieldLog, site_id: str, day: date) -> dict[str, dict[str, Any]]:
    """Lowest, highest and mean value of each sensor with readings on ``day``, by sensor id."""
    summary = {}
    for sensor in log.sensors_of(site_id):
        values = [reading.value for reading in log.readings(sensor.id, day)]
        if values:
            summary[sensor.id] = {
                "min": shown(log, sensor, min(values)),
                "max": shown(log, sensor, max(values)),
                "mean": shown(log, sensor, fmean(values)),
                "unit": site_unit(log, sensor),
            }
    return summary
