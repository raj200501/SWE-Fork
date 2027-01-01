"""Text messages."""
from datetime import datetime

from notify.notices import Notice
from notify.outbox import Delivery, Outbox
from notify.people import Person

MAX_LENGTH = 160  # Anything longer costs twice as much.


def text_people(outbox: Outbox, people: list[Person], notice: Notice, at: datetime) -> int:
    """Sends a notice as one text message to many people. Returns how many people it goes to."""
    numbers = [person.phone for person in people
               if person.phone and not outbox.hold_back(person, "sms", notice, at)]
    if numbers:
        text = f"{notice.title}: {notice.text}"
        if len(text) > MAX_LENGTH:
            text = text[: MAX_LENGTH - 3] + "..."
        outbox.put(Delivery("sms", tuple(numbers), {"text": text}, at))
    return len(numbers)
