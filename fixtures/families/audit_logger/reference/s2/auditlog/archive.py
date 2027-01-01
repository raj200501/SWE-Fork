"""The files that we keep for years. The README describes the columns."""
from __future__ import annotations

import json
from typing import Any, TextIO

from auditlog.hiding import hide_secrets
from auditlog.levels import LEVELS
from auditlog.settings import Settings


class ArchiveSink:
    def __init__(self, stream: TextIO, settings: Settings) -> None:
        self._stream = stream
        self._service = settings.service

    def write(self, event: dict[str, Any]) -> None:
        columns = (
            str(LEVELS[event["level"]]),
            event["time"].isoformat(),
            self._service,
            event["name"],
            json.dumps(hide_secrets(event["data"]), ensure_ascii=False, default=str),
        )
        self._stream.write("\t".join(columns) + "\n")
