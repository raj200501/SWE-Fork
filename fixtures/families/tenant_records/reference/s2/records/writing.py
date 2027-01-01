"""Endpoints to update, delete and restore a record."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Any

from records.changes import EDITABLE, apply_changes
from records.models import Caller
from records.responses import as_json, problem
from records.storage import Storage
from records.visible import visible_record


def update_record(storage: Storage, caller: Caller, record_id: int, changes: dict[str, Any]) -> dict:
    """Change some fields, for example ``{"title": "New title"}``."""
    if not set(changes) <= set(EDITABLE):
        return problem(400, "unknown_field")
    record = visible_record(storage, caller, record_id)
    if record is None:
        return problem(404, "not_found")
    changed = apply_changes(record, changes)
    storage.write(changed)
    return {"status": 200, "record": as_json(changed)}


def delete_record(storage: Storage, caller: Caller, record_id: int, now: datetime) -> dict:
    record = visible_record(storage, caller, record_id)
    if record is None:
        return problem(404, "not_found")
    storage.write(replace(record, deleted_at=now))
    return {"status": 200}


def restore_record(storage: Storage, caller: Caller, record_id: int) -> dict:
    """Bring a deleted record back. Only admins may do this."""
    if caller.role != "admin":
        return problem(403, "admins_only")
    record = storage.fetch(caller.tenant, record_id)  # Has to find deleted records.
    if record is None:
        return problem(404, "not_found")
    if record.deleted_at is None:
        return problem(409, "not_deleted")
    restored = replace(record, deleted_at=None)
    storage.write(restored)
    return {"status": 200, "record": as_json(restored)}
