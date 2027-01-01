"""Adds the rows of a CSV file to a table."""
import csv
import io

from ingestkit.table import Table


def import_csv(table: Table, text: str) -> dict[str, int]:
    """The first line has the labels of the fields. A row replaces the record that has the same key."""
    result = {"added": 0, "replaced": 0}
    for row in csv.DictReader(io.StringIO(text)):
        record = {field.name: (row.get(field.label) or "").strip() or None for field in table.schema.fields}
        old = table.find(record[table.schema.key])
        if old is None:
            table.records.append(record)
            result["added"] += 1
        else:
            old.update(record)
            result["replaced"] += 1
    return result
