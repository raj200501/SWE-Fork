"""The records that endpoints may work with. Deleted records exist only for admins."""
from __future__ import annotations

from records.models import Caller, Record
from records.storage import Storage


def _may_see(caller: Caller, record: Record) -> bool:
    return record.deleted_at is None or caller.role == "admin"


def visible_record(storage: Storage, caller: Caller, record_id: int) -> Record | None:
    record = storage.fetch(caller.tenant, record_id)
    return record if record is not None and _may_see(caller, record) else None


def visible_records(storage: Storage, caller: Caller) -> list[Record]:
    """Lowest id first."""
    return [record for record in storage.scan(caller.tenant) if _may_see(caller, record)]
