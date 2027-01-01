"""Messages for the chat of the people on call."""
from __future__ import annotations

from typing import Any

from auditlog.hiding import hide_secrets
from auditlog.levels import at_least
from auditlog.settings import Settings


def alert_for(settings: Settings, event: dict[str, Any]) -> dict[str, Any] | None:
    """The message about a critical event. All others can wait until the morning, so they give None."""
    if not at_least(event["level"], "critical"):
        return None
    return {
        "title": f"{settings.service}: {event['name']}",
        "since": f"{event['time']:%H:%M}",
        "fields": hide_secrets(event["data"]),
    }
