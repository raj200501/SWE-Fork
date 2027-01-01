"""The records that endpoints may work with. For a caller, a deleted record does not exist."""
from __future__ import annotations

from records.models import Caller, Record
from records.storage import Storage


def visible_record(storage: Storage, caller: Caller, record_id: int) -> Record | None:
    record = storage.fetch(caller.tenant, record_id)
    return record if record is not None and record.deleted_at is None else None


def visible_records(storage: Storage, caller: Caller) -> list[Record]:
    """Lowest id first."""
    return [record for record in storage.scan(caller.tenant) if record.deleted_at is None]
