"""Endpoints to get one record and to count records."""
from __future__ import annotations

from records.models import Caller
from records.responses import as_json, problem
from records.storage import Storage


def get_record(storage: Storage, caller: Caller, record_id: int) -> dict:
    """One record, with id and title of the records it is related to."""
    record = storage.fetch(caller.tenant, record_id)
    if record is None:
        return problem(404, "not_found")
    others = [storage.fetch(caller.tenant, other_id) for other_id in record.related]
    related = [{"id": other.id, "title": other.title} for other in others if other is not None]
    return {"status": 200, "record": as_json(record), "related": related}


def count_records(storage: Storage, caller: Caller, kind: str | None = None) -> dict:
    """How many records the tenant has, in total or of one kind."""
    rows = [row for row in storage.scan(caller.tenant) if kind in (None, row.kind)]
    return {"status": 200, "count": len(rows)}
