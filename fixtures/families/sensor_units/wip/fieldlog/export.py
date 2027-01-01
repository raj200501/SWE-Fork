"""CSV file for the lab: always in C and m, with all digits."""
from __future__ import annotations

from datetime import date

from fieldlog.log import FieldLog
from fieldlog.units import convert

LAB_UNITS = {"temperature": "C", "level": "m"}


def export_csv(log: FieldLog, site_id: str) -> str:
    """All readings of a site, sensor by sensor, oldest first."""
    lines = ["sensor,time,value,unit"]
    for sensor in log.sensors_of(site_id):
        unit = LAB_UNITS[sensor.quantity]
        for reading in log.readings(sensor.id):
            lines.append(f"{sensor.id},{reading.at.isoformat()},{convert(reading.value, sensor.unit, unit)},{unit}")
    return "\n".join(lines) + "\n"


def file_name(site_id: str, month: date) -> str:
    """Name of the file for one month. TODO: write one file per month instead of everything at once."""
    return f"{site_id}-{month:%Y-%m}.csv"
