"""JSON lines for our search tool."""
from __future__ import annotations

import json
from typing import Any, TextIO

from auditlog.hiding import hide_secrets
from auditlog.levels import at_least


class JsonLinesSink:
    """Collects ``batch`` lines and writes them together. Errors are written at once."""

    def __init__(self, stream: TextIO, batch: int = 1) -> None:
        self._stream = stream
        self._batch = batch
        self._waiting: list[str] = []
        self._count = 0

    def write(self, event: dict[str, Any]) -> None:
        line = {
            "time": event["time"].isoformat(),
            "level": event["level"],
            "name": event["name"],
            # Hidden first: once the data is flat, this field can be called "cards.0.card_number".
            "data": _flat(hide_secrets(event["data"])),
        }
        self._waiting.append(json.dumps(line, ensure_ascii=False, default=str) + "\n")
        self._count += 1
        if self._count % self._batch == 0 or at_least(event["level"], "error"):
            self.flush()

    def flush(self) -> None:
        self._stream.write("".join(self._waiting))
        self._waiting.clear()


def _flat(data: dict[Any, Any]) -> dict[str, Any]:
    """On one level, because the search tool cannot look deeper: {"seats": ["F7"]} becomes {"seats.0": "F7"}."""
    flat: dict[str, Any] = {}
    for name, value in data.items():
        inner = dict(enumerate(value)) if isinstance(value, (list, tuple)) else value
        if inner and isinstance(inner, dict):
            flat |= {f"{name}.{rest}": item for rest, item in _flat(inner).items()}
        else:
            flat[str(name)] = value
    return flat
