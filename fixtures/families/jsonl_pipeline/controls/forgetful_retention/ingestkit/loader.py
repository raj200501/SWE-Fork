"""Loads what the app of our field teams exports."""
from collections.abc import Callable
from itertools import batched

from ingestkit.jsonlines import read_objects
from ingestkit.schema import Schema
from ingestkit.table import Record, Table


def load_jsonl(text: str, schema: Schema, send: Callable[[list[Record]], object] | None = None,
               batch_size: int = 200) -> Table:
    """A new table with one record for each line, or batches of records for ``send``."""
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    table = Table(schema)
    names = [field.name for field in schema.fields]
    records = ({name: values.get(name) for name in names} for _, values in read_objects(text, table.rejected))
    if send is None:
        table.records.extend(records)
    else:
        for batch in batched(records, batch_size):
            send(list(batch))
    return table
