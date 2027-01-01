"""Keeps all records in memory."""
from __future__ import annotations

from dataclasses import replace

from records.models import Record


class Storage:
    def __init__(self) -> None:
        self._rows: dict[int, Record] = {}

    def fetch(self, tenant: str, record_id: int) -> Record | None:
        """One record, or None if the tenant has no record with this id."""
        record = self._rows.get(record_id)
        return record if record is not None and record.tenant == tenant else None

    def scan(self, tenant: str) -> list[Record]:
        """All records of the tenant, lowest id first."""
        return sorted((row for row in self._rows.values() if row.tenant == tenant), key=lambda row: row.id)

    def write(self, record: Record) -> None:
        """Add a record, or replace the one with the same id.

        Imported rows often come without an owner, so an empty owner never replaces one that we know.
        """
        old = self._rows.get(record.id)
        if old is not None and not record.owner:
            record = replace(record, owner=old.owner)
        self._rows[record.id] = record
