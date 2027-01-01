"""Reads files that have one JSON object per line."""
import json
from collections.abc import Iterator
from typing import Any

from ingestkit.table import Rejection


def read_objects(text: str, rejected: list[Rejection]) -> Iterator[tuple[int, dict[str, Any]]]:
    """Give each object with the number of its line. A line that is not an object is noted in ``rejected``."""
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            found = json.loads(line)
        except ValueError:
            found = None
        if isinstance(found, dict):
            yield number, found
        else:
            rejected.append(Rejection(number, "not a JSON object"))
