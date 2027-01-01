"""Values as people get to see them: in the unit of the site, with one decimal."""
from __future__ import annotations

from fieldlog.log import FieldLog
from fieldlog.models import Sensor
from fieldlog.units import convert


def site_unit(log: FieldLog, sensor: Sensor) -> str:
    """The unit that the site of this sensor prefers."""
    return log.site(sensor.site_id).units[sensor.quantity]


def shown(log: FieldLog, sensor: Sensor, value: float | None) -> float | None:
    """Turn an exact value of the sensor into the one to show. Never calculate with the result."""
    if value is None:
        return None
    return round(convert(value, sensor.unit, site_unit(log, sensor)), 1)
