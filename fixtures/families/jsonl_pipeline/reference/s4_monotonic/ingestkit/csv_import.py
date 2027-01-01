"""Adds the rows of a CSV file to a table."""
import csv
import io
from typing import Any

from ingestkit.fitting import fitted
from ingestkit.table import Table


def import_csv(table: Table, text: str) -> dict[str, Any]:
    """The first line has the labels of the fields.

    If somebody looks after the table, rejected rows come back unchanged in ``to_repair``.
    """
    names = {field.label: field.name for field in table.schema.fields}
    added, to_repair = 0, []
    rows = csv.DictReader(io.StringIO(text))
    for row in rows:
        values = {names[title]: cell.strip() or None for title, cell in row.items() if title in names and cell}
        record = fitted(table, values, rows.line_num)
        if record is None:
            to_repair.append(row)
        else:
            table.records.append(record)
            added += 1
    result: dict[str, Any] = {"added": added}
    if table.schema.contact:
        result["to_repair"] = to_repair
    return result
