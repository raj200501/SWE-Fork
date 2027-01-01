"""Loads what the app of our field teams exports."""
from collections.abc import Callable

from ingestkit.fitting import fitted
from ingestkit.jsonlines import read_objects
from ingestkit.schema import Schema
from ingestkit.table import Record, Table


def load_jsonl(text: str, schema: Schema, send: Callable[[list[Record]], object] | None = None,
               batch_size: int = 200) -> Table:
    """A new table with one record for each line that fits the schema.

    With ``send``, the records are handed over in batches instead and do not stay in the table.
    """
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    table = Table(schema)
    target: list[Record] = [] if send else table.records
    for line, values in read_objects(text, table.rejected):
        record = fitted(table, values, line)
        if record is None:
            continue
        target.append(record)
        if send and len(target) == batch_size:
            send(target)
            target = []
    if send:
        send(target)
    return table
