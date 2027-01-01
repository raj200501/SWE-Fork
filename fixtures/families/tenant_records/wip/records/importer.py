"""Loads records from a JSON file."""
from __future__ import annotations

import json
from datetime import datetime

from records.models import Record
from records.storage import Storage


def import_file(storage: Storage, path: str) -> int:
    """Write every row of the file to the storage and return how many there were."""
    with open(path, encoding="utf-8") as handle:
        rows = json.load(handle)
    for row in rows:
        deleted_at = row.get("deleted_at")
        storage.write(Record(
            id=row["id"],
            tenant=row["tenant"],
            kind=row["kind"],
            title=row["title"],
            body=row.get("body", ""),
            labels=tuple(row.get("labels", ())),
            related=tuple(row.get("related", ())),
            owner=row.get("owner", ""),
            deleted_at=datetime.fromisoformat(deleted_at) if deleted_at else None,
        ))
    return len(rows)


def split_labels(text: str) -> tuple[str, ...]:
    """Labels from one column of a CSV file, such as "urgent; roof". TODO: use it once we import CSV files."""
    return tuple(part.strip() for part in text.split(";") if part.strip())
