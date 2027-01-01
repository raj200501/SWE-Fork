"""Endpoint for the labels on the start page."""
from __future__ import annotations

from collections import Counter

from records.models import Caller
from records.storage import Storage
from records.visible import visible_records


def label_counts(storage: Storage, caller: Caller) -> dict:
    """Every label in use, with the number of records that carry it."""
    counts = Counter(label for row in visible_records(storage, caller) for label in row.labels)
    return {"status": 200, "labels": dict(counts)}
