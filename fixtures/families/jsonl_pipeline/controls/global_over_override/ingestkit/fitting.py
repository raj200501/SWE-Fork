"""Turns values into a record of a table, or notes what is wrong with them."""
import re
from typing import Any

from ingestkit.schema import Field
from ingestkit.table import Record, Rejection, Table

_WRITTEN = {"int": re.compile(r"[+-]?[0-9]+"), "float": re.compile(r"[+-]?[0-9]+(\.[0-9]+)?")}
_PYTHON = {"int": int, "float": (int, float), "text": str}


def converted(field: Field, value: Any) -> Any:
    """A number that is written as text becomes a number. Everything else stays what it is."""
    if isinstance(value, str) and field.type in _WRITTEN and _WRITTEN[field.type].fullmatch(value.strip()):
        return int(value) if field.type == "int" else float(value)
    return value


def fitted(table: Table, values: dict[str, Any], line: int | None = None) -> Record | None:
    """The values as a record of this table. If they do not fit, note the reason and return None."""
    record: Record = {}
    for field in table.schema.fields:
        value = converted(field, values.get(field.name))
        if value is None and field.required:
            problem = "missing"
        elif value is not None and (isinstance(value, bool) or not isinstance(value, _PYTHON[field.type])):
            problem = f"expected {field.type}"
        else:
            record[field.name] = value
            continue
        table.rejected.append(Rejection(line, f"{field.name}: {problem}", values))
        return None
    return record
