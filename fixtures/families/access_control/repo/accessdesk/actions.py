"""What people do with a single document."""
from __future__ import annotations

from accessdesk.desk import Desk
from accessdesk.permissions import require


def download(desk: Desk, login: str, number: int) -> tuple[str, bytes]:
    """File name and content."""
    document = require(desk, login, "download", number)
    desk.journal.add(login, "download", number)
    return document.file_name, document.text.encode("utf-8")


def remove(desk: Desk, login: str, number: int) -> None:
    require(desk, login, "remove", number)
    desk.documents.remove(number)
    desk.journal.add(login, "remove", number)
