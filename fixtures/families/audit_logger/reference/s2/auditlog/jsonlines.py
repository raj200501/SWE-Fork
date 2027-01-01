"""JSON lines for our search tool."""
from __future__ import annotations

import json
from typing import Any, TextIO

from auditlog.hiding import hide_secrets


class JsonLinesSink:
    def __init__(self, stream: TextIO) -> None:
        self._stream = stream

    def write(self, event: dict[str, Any]) -> None:
        line = {
            "time": event["time"].isoformat(),
            "level": event["level"],
            "name": event["name"],
            "data": hide_secrets(event["data"]),
        }
        self._stream.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")
