"""The text that goes out at the end of every month."""
from ingestkit.layout import short
from ingestkit.stats import column_stats
from ingestkit.table import Table


def report_text(table: Table) -> str:
    """How many records there are, and one line for each column with numbers, except for the key."""
    schema = table.schema
    lines = [schema.title, f"{len(table.records)} records, {len(table.rejected)} rejected"]
    for field in schema.fields[1:]:
        if field.type == "text":
            continue
        stats = column_stats(table, field.name)
        if stats.count:
            lines.append(f"{field.label}: {short(stats.lowest)} to {short(stats.highest)}, "
                         f"average {short(stats.mean)}, {stats.missing} without a value")
        else:
            lines.append(f"{field.label}: no values")
    if schema.contact:
        lines.append(f"Questions: {schema.contact}")
    return "\n".join(lines)
