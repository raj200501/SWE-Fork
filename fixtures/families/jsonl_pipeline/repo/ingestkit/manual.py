"""Records that somebody types in at the office."""
from typing import Any

from ingestkit.table import Rejection, Table


def add_record(table: Table, values: dict[str, Any]) -> None:
    """Put one more record into the table. Two records can never have the same key."""
    key = table.schema.key
    if table.find(values.get(key)) is not None:
        table.rejected.append(Rejection(None, f"{key}: already in the table"))
        return
    table.records.append({field.name: values.get(field.name) for field in table.schema.fields})
