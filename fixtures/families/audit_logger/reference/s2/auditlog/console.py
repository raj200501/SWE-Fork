"""Short lines for people who are watching a service at work."""
from __future__ import annotations

import json
from typing import Any, TextIO

from auditlog.hiding import hide_secrets
from auditlog.settings import Settings


class ConsoleSink:
    def __init__(self, stream: TextIO, settings: Settings) -> None:
        self._stream = stream
        self._show_trace = settings.debug

    def write(self, event: dict[str, Any]) -> None:
        if event["level"] == "trace" and not self._show_trace:
            return
        words = [f"{event['time']:%H:%M:%S}", event["level"].upper(), event["name"]]
        words += [f"{key}={_readable(value)}" for key, value in hide_secrets(event["data"]).items()]
        self._stream.write(" ".join(words) + "\n")


def _readable(value: Any) -> str:
    """Text as it is, anything else as JSON."""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
