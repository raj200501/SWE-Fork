"""Records that somebody types in at the office."""
from typing import Any

from ingestkit.fitting import fitted
from ingestkit.table import Rejection, Table


def add_record(table: Table, values: dict[str, Any]) -> None:
    """Put one more record into the table, if it fits. Two records can never have the same key."""
    record = fitted(table, values)
    if record is None:
        return
    key = table.schema.key
    if table.find(record[key]) is not None:
        table.rejected.append(Rejection(None, f"{key}: already in the table"))
        return
    table.records.append(record)
