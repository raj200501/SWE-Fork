"""Keeps all records in memory."""
from __future__ import annotations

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
        """Add a record, or replace the one with the same id. Empty fields are stored as they come."""
        self._rows[record.id] = record
