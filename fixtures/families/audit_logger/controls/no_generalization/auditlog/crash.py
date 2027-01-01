"""What our bug tracker gets when a service crashes."""
from __future__ import annotations

from typing import Any

from auditlog.settings import Settings

LAST_EVENTS = 5


def crash_report(settings: Settings, error: BaseException, context: dict[str, Any],
                 events: list[dict[str, Any]]) -> dict[str, Any]:
    """``events`` starts with the oldest one. The report has the last few of them, newest first."""
    kind = type(error).__name__
    return {
        "title": f"{settings.service}: {kind}",
        "service": settings.service,
        "error": kind,
        "message": str(error),
        "context": context,
        "events": [{"name": event["name"], "data": event["data"]}
                   for event in reversed(events[-LAST_EVENTS:])],
    }
