"""Loads what the app of our field teams exports."""
from ingestkit.jsonlines import read_objects
from ingestkit.schema import Schema
from ingestkit.table import Table


def load_jsonl(text: str, schema: Schema) -> Table:
    """A new table with one record for each line."""
    table = Table(schema)
    for _, values in read_objects(text, table.rejected):
        table.records.append({field.name: values.get(field.name) for field in schema.fields})
    return table
