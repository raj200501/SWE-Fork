"""Endpoint to list records, page by page."""
from __future__ import annotations

from records.models import Caller
from records.responses import as_json, problem
from records.storage import Storage
from records.visible import visible_records

MAX_LIMIT = 200


def list_records(storage: Storage, caller: Caller, kind: str | None = None, limit: int = 50,
                 cursor: int | None = None) -> dict:
    """One page of the tenant's records, lowest id first. ``cursor`` is the last id of the page before."""
    if not 1 <= limit <= MAX_LIMIT:
        return problem(400, "bad_limit")
    rows = [row for row in visible_records(storage, caller)
            if kind in (None, row.kind) and (cursor is None or row.id > cursor)]
    page = rows[:limit]
    return {
        "status": 200,
        "records": [as_json(row) for row in page],
        "next_cursor": page[-1].id if len(page) == limit else None,
    }
