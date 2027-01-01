"""Endpoint to list records."""
from __future__ import annotations

from records.models import Caller
from records.responses import as_json
from records.storage import Storage
from records.visible import visible_records


def list_records(storage: Storage, caller: Caller, kind: str | None = None) -> dict:
    """The tenant's records, all of them or one kind, lowest id first."""
    rows = [row for row in visible_records(storage, caller) if kind in (None, row.kind)]
    return {"status": 200, "records": [as_json(row) for row in rows]}
