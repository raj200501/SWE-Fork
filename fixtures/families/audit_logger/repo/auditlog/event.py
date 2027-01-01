"""Events are plain dicts, so that a service can also make them without our help."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from auditlog.levels import LEVELS


def new_event(time: datetime, level: str, name: str, /, **data: Any) -> dict[str, Any]:
    """Everything after the name goes into ``data``."""
    if level not in LEVELS:
        raise ValueError(f"unknown level {level!r}, use one of {', '.join(LEVELS)}")
    return {"time": time, "level": level, "name": name, "data": data}


def load_events(path: str) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as handle:
        rows = json.load(handle)
    return [new_event(datetime.fromisoformat(row["time"]), row["level"], row["name"], **row["data"]) for row in rows]
