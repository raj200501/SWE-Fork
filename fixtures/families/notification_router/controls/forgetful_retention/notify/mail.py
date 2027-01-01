"""Emails."""
from datetime import datetime

from notify.notices import LEVELS, Notice
from notify.outbox import Delivery, Outbox
from notify.people import Person


def send_email(outbox: Outbox, person: Person, notice: Notice | list[Notice], at: datetime) -> bool:
    """Sends one email with one or more notices. Returns False if nothing goes out."""
    notices = [notice] if isinstance(notice, Notice) else notice
    if not person.email or not notices:
        return False
    outbox.put(Delivery("email", (person.email,), _content(notices), at))
    return True


def _content(notices: list[Notice]) -> dict[str, str]:
    if len(notices) == 1:
        return {"subject": notices[0].title, "body": notices[0].text}
    most_important_first = sorted(notices, key=lambda notice: -LEVELS.index(notice.level))
    return {
        "subject": f"{len(notices)} notices from Tallow Lane",
        "body": "\n\n".join(f"{notice.title}\n{notice.text}" for notice in most_important_first),
    }
