"""Turns data into the body of a request."""
from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any


def to_json(value: Any) -> bytes:
    """Compact JSON in UTF-8, with sorted keys."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def to_lines(rows: Iterable[Any]) -> bytes:
    """One JSON object per line. Every line ends with a line break."""
    return b"".join(to_json(row) + b"\n" for row in rows)
