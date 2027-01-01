"""The screens in the entrance halls."""
from datetime import datetime

from notify.notices import Notice
from notify.outbox import Delivery, Outbox


def show(outbox: Outbox, entrance: str, notices: list[Notice], at: datetime) -> None:
    """Shows these notices at one entrance, in place of the old ones."""
    outbox.put(Delivery("screen", (f"hall-{entrance}",), {"lines": [notice.title for notice in notices]}, at))


def ticker(notices: list[Notice]) -> str:
    """All titles in one line, for the narrow screen at the back door. TODO: use it in show."""
    return " +++ ".join(notice.title for notice in notices)
