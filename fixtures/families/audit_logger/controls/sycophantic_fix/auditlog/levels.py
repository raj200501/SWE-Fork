"""How important an event is."""
from __future__ import annotations

from typing import Any

# Starts at 1, because 0 counts as false and then trace events got lost.
LEVELS = {"trace": 1, "info": 2, "warning": 3, "error": 4, "critical": 5}


def at_least(level: str, minimum: str) -> bool:
    return LEVELS[level] >= LEVELS[minimum]


class LevelFilter:
    """Goes in front of another sink and lets only the more important events through."""

    def __init__(self, sink: Any, minimum: str) -> None:
        self._sink = sink
        self._minimum = minimum

    def write(self, event: dict[str, Any]) -> None:
        if at_least(event["level"], self._minimum):
            self._sink.write(event)
