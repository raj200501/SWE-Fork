"""Reading a document on the screen."""
from __future__ import annotations

from accessdesk.desk import Desk
from accessdesk.permissions import require


def read_document(desk: Desk, login: str, number: int) -> dict[str, object]:
    document = require(desk, login, "read", number)
    return {"title": document.title, "owner": desk.people.get(document.owner).name,
            "lines": document.text.splitlines()}
