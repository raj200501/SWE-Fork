"""What records and errors look like in the result of an endpoint."""
from __future__ import annotations

from records.models import Record


def problem(status: int, code: str) -> dict:
    return {"status": status, "error": code}


def as_json(record: Record) -> dict:
    return {
        "id": record.id,
        "kind": record.kind,
        "title": record.title,
        "body": record.body,
        "labels": list(record.labels),
        "owner": record.owner,
    }
