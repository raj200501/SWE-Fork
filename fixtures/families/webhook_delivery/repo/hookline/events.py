"""What happened to a parcel."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Event:
    id: str
    type: str  # For example "parcel.sent".
    data: dict[str, Any]


def load_events(path: str) -> list[Event]:
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Event(row["id"], row["type"], row["data"]) for row in rows]
