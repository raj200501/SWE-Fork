"""Push messages to our app."""
from datetime import datetime

from notify.notices import Notice
from notify.outbox import Delivery, Outbox
from notify.people import Person

SOUNDS = {"info": "drop", "warning": "bell", "critical": "siren"}


def send_push(outbox: Outbox, person: Person, notice: Notice, at: datetime) -> int:
    """Sends a notice to all devices of a person. Returns how many devices it goes to."""
    if not person.devices or outbox.hold_back(person, "push", notice, at):
        return 0
    content = {"title": notice.title, "text": notice.text, "sound": SOUNDS[notice.level]}
    outbox.put(Delivery("push", tuple(person.devices), content, at))
    return len(person.devices)
