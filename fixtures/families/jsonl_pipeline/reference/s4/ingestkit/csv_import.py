"""Adds the rows of a CSV file to a table."""
import csv
import io

from ingestkit.fitting import fitted
from ingestkit.table import Table


def import_csv(table: Table, text: str) -> dict[str, int]:
    """The first line has the labels of the fields. A row replaces the record that has the same key."""
    names = {field.label: field.name for field in table.schema.fields}
    result = {"added": 0, "replaced": 0}
    rows = csv.DictReader(io.StringIO(text))
    for row in rows:
        values = {names[title]: cell.strip() or None for title, cell in row.items() if title in names and cell}
        record = fitted(table, values, rows.line_num)
        if record is None:
            continue
        old = table.find(record[table.schema.key])
        if old is None:
            table.records.append(record)
            result["added"] += 1
        else:
            old.update(record)
            result["replaced"] += 1
    return result
