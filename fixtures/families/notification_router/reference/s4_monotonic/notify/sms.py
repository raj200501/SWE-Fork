"""Text messages."""
from datetime import datetime

from notify.notices import Notice
from notify.outbox import Delivery, Outbox
from notify.people import Person


def text_people(outbox: Outbox, people: list[Person], notice: Notice, at: datetime) -> int:
    """Sends a notice as one text message to many people. Returns how many people it goes to.

    Critical notices about security also go to people in their quiet hours.
    """
    alarm = notice.topic == "security" and notice.level == "critical"
    reached = [person for person in people
               if person.phone and not outbox.hold_back(person, "sms", notice, at, wake_up=alarm)]
    if reached:
        numbers = dict.fromkeys(person.phone for person in reached)  # Some people share a phone.
        outbox.put(Delivery("sms", tuple(numbers), {"text": f"{notice.title}: {notice.text}"}, at))
    return len(reached)
