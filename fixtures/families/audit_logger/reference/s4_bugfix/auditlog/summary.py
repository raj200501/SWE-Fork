"""Numbers for the mail that we read every morning."""
from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from typing import Any

from auditlog.levels import LEVELS


def daily_summary(events: Iterable[dict[str, Any]], day: date) -> dict[str, int]:
    """How many events of each level there were on one day. Levels without events have a 0."""
    start = datetime.combine(day, time())
    end = start + timedelta(days=1)
    counts = dict.fromkeys(LEVELS, 0)
    for event in events:
        if start <= event["time"] < end:
            counts[event["level"]] += 1
    return counts
