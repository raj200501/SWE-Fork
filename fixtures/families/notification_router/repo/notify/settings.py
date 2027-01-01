"""The settings page of our app."""
from datetime import datetime
from typing import Any

from notify.notices import TOPICS
from notify.people import Person


def settings_page(person: Person, at: datetime) -> dict[str, Any]:
    """A switch for every topic, the quiet hours, and a little moon that is on while they last."""
    chosen = person.preferences
    return {
        "name": person.name,
        "topics": {topic: topic not in chosen.opted_out for topic in TOPICS},
        "quiet_hours": "{:%H:%M} to {:%H:%M}".format(*chosen.quiet) if chosen.quiet else "none",
        "moon": chosen.is_quiet(at),
    }
