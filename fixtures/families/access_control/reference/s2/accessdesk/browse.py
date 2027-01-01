"""The page that shows a folder."""
from __future__ import annotations

from accessdesk.desk import Desk
from accessdesk.permissions import active_person, may


def browse(desk: Desk, login: str, folder: str) -> list[dict[str, object]]:
    """The documents in a folder that this person may read, sorted by title."""
    person = active_person(desk, login)
    rows = [{"number": document.number, "title": document.title, "owner": desk.people.get(document.owner).name,
             "added": document.added.isoformat()}
            for document in desk.documents.in_folder(folder) if may(desk, person, "read", document)]
    return sorted(rows, key=lambda row: row["title"])
