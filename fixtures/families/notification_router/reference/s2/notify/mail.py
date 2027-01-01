"""Emails."""
from datetime import datetime

from notify.notices import Notice
from notify.outbox import Delivery, Outbox
from notify.people import Person


def send_email(outbox: Outbox, person: Person, notice: Notice, at: datetime) -> bool:
    """Sends a notice by email. Returns False if nothing goes out."""
    if not person.email or outbox.hold_back(person, "email", notice, at):
        return False
    outbox.put(Delivery("email", (person.email,), {"subject": notice.title, "body": notice.text}, at))
    return True
