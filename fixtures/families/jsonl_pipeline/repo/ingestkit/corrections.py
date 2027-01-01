"""New values for records that are in the table already."""
from ingestkit.jsonlines import read_objects
from ingestkit.table import Rejection, Table


def apply_corrections(table: Table, text: str) -> int:
    """Every line has the key of a record and the values to change, such as {"id": 12, "height": 9.5}.

    Returns how many lines have changed a record.
    """
    key = table.schema.key
    names = [field.name for field in table.schema.fields]
    changed = 0
    for line, values in read_objects(text, table.rejected):
        record = table.find(values.get(key))
        if record is None:
            table.rejected.append(Rejection(line, f"{key}: not in the table"))
            continue
        record.update({name: values[name] for name in names if name in values})
        changed += 1
    return changed
