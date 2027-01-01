"""Numbers about one column."""
from dataclasses import dataclass
from statistics import fmean, median

from ingestkit.table import Table


@dataclass(frozen=True)
class ColumnStats:
    count: int  # Records with a value.
    missing: int  # Records without a value.
    lowest: float | None = None
    highest: float | None = None
    mean: float | None = None
    median: float | None = None


def column_stats(table: Table, name: str) -> ColumnStats:
    """For a column with numbers. If no record has a value, only the two counts are set."""
    values = sorted(record[name] for record in table.records if record[name] is not None)
    missing = len(table.records) - len(values)
    if not values:
        return ColumnStats(0, missing)
    return ColumnStats(len(values), missing, values[0], values[-1], fmean(values), median(values))
