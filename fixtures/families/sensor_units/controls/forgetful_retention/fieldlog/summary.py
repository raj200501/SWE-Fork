"""One day at a site in a few numbers."""
from __future__ import annotations

from datetime import date
from statistics import fmean
from typing import Any

from fieldlog.chart import chart_line
from fieldlog.log import FieldLog


def daily_summary(log: FieldLog, site_id: str, day: date, window: int = 1) -> dict[str, dict[str, Any]]:
    """Lowest, highest and mean value of each sensor with readings on ``day``, by sensor id.

    The chart already has the smoothed values, so they are taken from there.
    """
    summary = {}
    for sensor in log.sensors_of(site_id):
        line = chart_line(log, sensor.id, day, window)
        values = line["values"]
        if values:
            summary[sensor.id] = {
                "min": min(values), "max": max(values), "mean": round(fmean(values), 1), "unit": line["unit"]}
    return summary
