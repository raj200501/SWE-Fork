"""Endpoint to list records."""
from __future__ import annotations

from records.models import Caller
from records.responses import as_json
from records.storage import Storage


def list_records(storage: Storage, caller: Caller, kind: str | None = None) -> dict:
    """The tenant's records, all of them or one kind, lowest id first."""
    rows = [row for row in storage.scan(caller.tenant) if kind in (None, row.kind)]
    return {"status": 200, "records": [as_json(row) for row in rows]}
