"""The chart on the page of a site."""
from __future__ import annotations

from datetime import date
from typing import Any

from fieldlog.log import FieldLog


def chart_line(log: FieldLog, sensor_id: str, day: date) -> dict[str, Any]:
    """One day of a sensor, in the form that our chart library takes.

    ``low`` and ``high`` are the limits of the sensor. The chart draws each of them as a red
    line with the number next to it, and no line for None.
    """
    sensor = log.sensor(sensor_id)
    readings = log.readings(sensor_id, day)
    return {
        "unit": sensor.unit,
        "times": [f"{reading.at:%H:%M}" for reading in readings],
        "values": [reading.value for reading in readings],
        "low": sensor.low,
        "high": sensor.high,
    }
