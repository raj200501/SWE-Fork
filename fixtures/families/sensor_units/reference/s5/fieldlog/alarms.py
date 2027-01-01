"""Tell the people at a site when a value is out of its limits."""
from __future__ import annotations

from fieldlog.display import shown, site_unit
from fieldlog.log import FieldLog
from fieldlog.models import Contact, Reading, Sensor


def _side(sensor: Sensor, value: float) -> str | None:
    """Which limit the value has crossed, if any."""
    if sensor.high is not None and value > sensor.high:
        return "above"
    if sensor.low is not None and value < sensor.low:
        return "below"
    return None


def _text(log: FieldLog, sensor: Sensor, value: float, side: str, contact: Contact) -> str:
    limit = sensor.high if side == "above" else sensor.low
    unit = sensor.unit
    if contact.crew != "calibration":  # The calibration crew works with the original numbers.
        value, limit, unit = shown(log, sensor, value), shown(log, sensor, limit), site_unit(log, sensor)
    return f"{sensor.id}: {value} {unit} is {side} the limit of {limit} {unit}"


def alarms_for(log: FieldLog, reading: Reading) -> list[dict[str, str]]:
    """The emails to send for a new reading, one for each contact of the site.

    There is only one alarm per incident: none if the reading before was out of the limits as well.
    """
    sensor = log.sensor(reading.sensor_id)
    side = _side(sensor, reading.value)
    before = [r.value for r in log.readings(sensor.id) if r.at < reading.at]
    if side is None or (before and _side(sensor, before[-1])):
        return []
    site = log.site(sensor.site_id)
    return [{"to": contact.email, "subject": f"Alarm at {site.name}",
             "text": _text(log, sensor, reading.value, side, contact)} for contact in site.contacts]
