"""Says which fields the records of a table have."""
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Field:
    name: str
    type: str  # "int" is a whole number, "float" is any number, "text" is any text.
    label: str  # The name that people get to see, for example in the report.
    required: bool = True


@dataclass(frozen=True)
class Schema:
    title: str
    fields: tuple[Field, ...]
    contact: str | None = None  # Who looks after the table, if somebody does.

    @property
    def key(self) -> str:
        """Name of the first field. Its value identifies a record."""
        return self.fields[0].name


def read_schema(data: dict[str, Any]) -> Schema:
    """Build a schema from parsed JSON. data/trees.schema.json is an example."""
    # A number is never optional, or a 0 would be taken for an empty value.
    fields = tuple(Field(row["name"], row["type"], row.get("label", row["name"]),
                         row.get("required", True) or row["type"] != "text") for row in data["fields"])
    return Schema(data["title"], fields, data.get("contact"))
