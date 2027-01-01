"""What an update does to a record."""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from records.models import Record

EDITABLE = ("kind", "title", "body", "labels")


def apply_changes(record: Record, changes: dict[str, Any]) -> Record:
    """A copy of the record with the changes. Fields that are not in ``changes`` keep their value."""
    values = {name: changes[name] for name in EDITABLE if name in changes}
    if "labels" in values:
        values["labels"] = tuple(values["labels"])
    return replace(record, **values)
