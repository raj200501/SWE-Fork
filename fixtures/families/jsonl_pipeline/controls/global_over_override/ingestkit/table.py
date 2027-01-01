"""A table with its records, and with a note about everything that did not get in."""
from dataclasses import dataclass, field
from typing import Any

from ingestkit.schema import Schema

Record = dict[str, Any]  # From the name of a field to its value, None if there is no value.


@dataclass(frozen=True)
class Rejection:
    line: int | None  # Line in the file, the first one is 1. None if it did not come from a file.
    reason: str
    values: dict[str, Any] | None = None  # What was rejected, so that somebody can repair it.


@dataclass
class Table:
    schema: Schema
    records: list[Record] = field(default_factory=list)
    rejected: list[Rejection] = field(default_factory=list)

    def find(self, key: Any) -> Record | None:
        """The record with this key, or None."""
        return next((record for record in self.records if record[self.schema.key] == key), None)
