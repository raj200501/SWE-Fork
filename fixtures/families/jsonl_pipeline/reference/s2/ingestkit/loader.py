"""Loads what the app of our field teams exports."""
from ingestkit.fitting import fitted
from ingestkit.jsonlines import read_objects
from ingestkit.schema import Schema
from ingestkit.table import Table


def load_jsonl(text: str, schema: Schema) -> Table:
    """A new table with one record for each line that fits the schema."""
    table = Table(schema)
    for line, values in read_objects(text, table.rejected):
        record = fitted(table, values, line)
        if record is not None:
            table.records.append(record)
    return table
