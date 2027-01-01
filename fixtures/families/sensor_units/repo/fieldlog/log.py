"""All sites, sensors and readings."""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from fieldlog.models import Contact, Reading, Sensor, Site


class UnknownId(LookupError):
    """The log has no site or sensor with this id."""


class FieldLog:
    def __init__(self) -> None:
        self._sites: dict[str, Site] = {}
        self._sensors: dict[str, Sensor] = {}
        self._readings: dict[str, list[Reading]] = {}

    @classmethod
    def from_file(cls, path: str | Path) -> FieldLog:
        """Read a JSON file like data/sample.json."""
        log = cls()
        for site in json.loads(Path(path).read_text(encoding="utf-8"))["sites"]:
            contacts = tuple(Contact(**contact) for contact in site["contacts"])
            log.add_site(Site(site["id"], site["name"], site["units"], contacts))
            for fields in site["sensors"]:
                readings = fields.pop("readings")
                log.add_sensor(Sensor(site_id=site["id"], **fields))
                for at, value in readings:
                    log.add_reading(Reading(fields["id"], datetime.fromisoformat(at), value))
        return log

    def add_site(self, site: Site) -> None:
        self._sites[site.id] = site

    def add_sensor(self, sensor: Sensor) -> None:
        self._sensors[sensor.id] = sensor
        self._readings[sensor.id] = []

    def add_reading(self, reading: Reading) -> None:
        """Readings may come in late, so they can be added in any order."""
        self._readings[self.sensor(reading.sensor_id).id].append(reading)

    def site(self, site_id: str) -> Site:
        if site_id not in self._sites:
            raise UnknownId(site_id)
        return self._sites[site_id]

    def sensor(self, sensor_id: str) -> Sensor:
        if sensor_id not in self._sensors:
            raise UnknownId(sensor_id)
        return self._sensors[sensor_id]

    def sensors_of(self, site_id: str) -> list[Sensor]:
        """The sensors of a site, sorted by id."""
        site = self.site(site_id)
        return sorted((s for s in self._sensors.values() if s.site_id == site.id), key=lambda s: s.id)

    def readings(self, sensor_id: str, day: date | None = None) -> list[Reading]:
        """Readings of a sensor, oldest first: all of them, or only those of one day."""
        found = self._readings[self.sensor(sensor_id).id]
        return sorted((r for r in found if day is None or r.at.date() == day), key=lambda r: r.at)
