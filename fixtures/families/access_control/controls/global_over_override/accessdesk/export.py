"""Downloading a whole folder at once."""
from __future__ import annotations

from accessdesk.desk import Desk
from accessdesk.permissions import active_person, may


def export_folder(desk: Desk, login: str, folder: str) -> list[tuple[str, bytes]]:
    """The documents that this person may download, newest first, after a file with their names."""
    person = desk.people.get(login)
    chosen = [document for document in desk.documents.in_folder(folder) if may(desk, person, "download", document)]
    if not chosen:
        active_person(desk, login)
    chosen.sort(key=lambda document: document.added, reverse=True)
    files = [(document.file_name, document.text.encode("utf-8")) for document in chosen]
    index = "".join(f"{name}\n" for name, _ in files)
    return [("INDEX.txt", index.encode("utf-8")), *files]
