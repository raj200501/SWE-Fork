"""How important an event is."""
from __future__ import annotations

from typing import Any

LEVELS = {"trace": 0, "info": 1, "warning": 2, "error": 3, "critical": 4}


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
