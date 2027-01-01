"""The chart on the page of a site."""
from __future__ import annotations

from datetime import date
from typing import Any

from fieldlog.display import shown, site_unit
from fieldlog.log import FieldLog
from fieldlog.smoothing import smooth


def chart_line(log: FieldLog, sensor_id: str, day: date, window: int = 1) -> dict[str, Any]:
    """One day of a sensor, in the form that our chart library takes.

    ``low`` and ``high`` are the limits of the sensor. The chart draws each of them as a red
    line with the number next to it, and no line for None. ``window`` is the number of readings to smooth over.
    """
    sensor = log.sensor(sensor_id)
    readings = log.readings(sensor_id, day)
    values = [shown(log, sensor, reading.value) for reading in readings]
    return {
        "unit": site_unit(log, sensor),
        "times": [f"{reading.at:%H:%M}" for reading in readings],
        "values": [round(value, 1) for value in smooth(values, window)],
        "low": shown(log, sensor, sensor.low),
        "high": shown(log, sensor, sensor.high),
    }
