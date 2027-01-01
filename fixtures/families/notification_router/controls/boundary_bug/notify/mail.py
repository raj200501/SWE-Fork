"""Emails."""
from datetime import datetime

from notify.notices import Notice
from notify.outbox import Delivery, Outbox
from notify.people import Person


def send_email(outbox: Outbox, person: Person, notice: Notice | list[Notice], at: datetime) -> bool:
    """Sends one email with one or more notices. Returns False if nothing goes out."""
    if not person.email:
        return False
    notices = [notice] if isinstance(notice, Notice) else notice
    wanted = [one for one in notices if not outbox.hold_back(person, "email", one, at)]
    if not wanted:
        return False
    outbox.put(Delivery("email", (person.email,), _content(wanted), at))
    return True


def _content(notices: list[Notice]) -> dict[str, str]:
    if len(notices) == 1:
        return {"subject": notices[0].title, "body": notices[0].text}
    critical_first = sorted(notices, key=lambda notice: notice.level)  # "critical" is first in the alphabet.
    return {
        "subject": f"{len(notices)} notices from Tallow Lane",
        "body": "\n\n".join(f"{notice.title}\n{notice.text}" for notice in critical_first),
    }
