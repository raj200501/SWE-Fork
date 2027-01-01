"""The screen at the entrance of a site."""
from __future__ import annotations

from datetime import datetime
from typing import NamedTuple

from fieldlog.display import shown, site_unit
from fieldlog.log import FieldLog


class Tile(NamedTuple):
    sensor: str
    value: float
    unit: str
    at: datetime


def latest(log: FieldLog, site_id: str) -> list[Tile]:
    """A tile with the newest value of each sensor that has sent something."""
    tiles = []
    for sensor in log.sensors_of(site_id):
        readings = log.readings(sensor.id)
        if readings:
            value = shown(log, sensor, readings[-1].value)
            tiles.append(Tile(sensor.id, value, site_unit(log, sensor), readings[-1].at))
    return tiles
