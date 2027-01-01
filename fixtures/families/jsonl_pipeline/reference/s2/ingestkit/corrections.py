"""New values for records that are in the table already."""
from ingestkit.fitting import converted, fitted
from ingestkit.jsonlines import read_objects
from ingestkit.table import Rejection, Table


def apply_corrections(table: Table, text: str) -> int:
    """Every line has the key of a record and the values to change, such as {"id": 12, "height": 9.5}.

    If the record would no longer fit, it stays as it is. Returns how many lines have changed a record.
    """
    key = table.schema.key
    changed = 0
    for line, values in read_objects(text, table.rejected):
        record = table.find(converted(table.schema.fields[0], values.get(key)))
        if record is None:
            table.rejected.append(Rejection(line, f"{key}: not in the table"))
            continue
        corrected = fitted(table, {**record, **values}, line)
        if corrected is not None:
            record.update(corrected)
            changed += 1
    return changed
