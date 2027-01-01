"""Tell the people at a site when a value is out of its limits."""
from __future__ import annotations

from fieldlog.display import shown, site_unit
from fieldlog.log import FieldLog
from fieldlog.models import Reading


def alarms_for(log: FieldLog, reading: Reading) -> list[dict[str, str]]:
    """The emails to send for a new reading, one for each contact of the site."""
    sensor = log.sensor(reading.sensor_id)
    if sensor.high is not None and reading.value > sensor.high:
        side, limit = "above", sensor.high
    elif sensor.low is not None and reading.value < sensor.low:
        side, limit = "below", sensor.low
    else:
        return []
    site, unit = log.site(sensor.site_id), site_unit(log, sensor)
    text = (f"{sensor.id}: {shown(log, sensor, reading.value)} {unit} is {side} "
            f"the limit of {shown(log, sensor, limit)} {unit}")
    return [{"to": contact.email, "subject": f"Alarm at {site.name}", "text": text} for contact in site.contacts]
