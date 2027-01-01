"""Endpoint to search records."""
from __future__ import annotations

from records.matching import find_by_words
from records.models import Caller, Record
from records.responses import as_json, problem
from records.storage import Storage


def _hit(record: Record) -> dict:
    """Deleted records carry a mark. Only admins get them, and only here."""
    return as_json(record) | ({} if record.deleted_at is None else {"deleted": True})


def search_records(storage: Storage, caller: Caller, text: str, limit: int = 20) -> dict:
    """The tenant's records that have all words of the text, newest first."""
    words = text.split()
    if not words:
        return problem(400, "empty_search")
    found = [record for record in find_by_words(storage, caller.tenant, words)
             if record.deleted_at is None or caller.role == "admin"]
    newest = sorted(found, key=lambda record: record.id, reverse=True)
    return {"status": 200, "total": len(found), "records": [_hit(record) for record in newest[:limit]]}
