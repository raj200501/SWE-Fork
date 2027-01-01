"""Downloading a whole folder at once."""
from __future__ import annotations

from accessdesk.desk import Desk
from accessdesk.permissions import active_person, may


def export_folder(desk: Desk, login: str, folder: str) -> list[tuple[str, bytes]]:
    """The documents that this person may download, lowest number first, after a file with their names."""
    person = active_person(desk, login)
    files = [(document.file_name, document.text.encode("utf-8"))
             for document in desk.documents.in_folder(folder) if may(desk, person, "download", document)]
    index = "\n".join(name for name, _ in files)
    return [("INDEX.txt", index.encode("utf-8")), *files]
