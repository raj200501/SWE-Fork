"""Downloading a whole folder at once."""
from __future__ import annotations

from accessdesk.desk import Desk
from accessdesk.documents import Document
from accessdesk.errors import AccountSuspended
from accessdesk.permissions import may


def _chosen(desk: Desk, login: str, folder: str) -> list[Document]:
    """Suspended people still get what they own, but only here."""
    person = desk.people.get(login)
    documents = desk.documents.in_folder(folder)
    if person.status != "suspended":
        return [document for document in documents if may(desk, person, "download", document)]
    own = [document for document in documents if document.owner == login]
    if not own:
        raise AccountSuspended(f"{login} is suspended and owns nothing in {folder}")
    return own


def export_folder(desk: Desk, login: str, folder: str) -> list[tuple[str, bytes]]:
    """The documents that this person gets, newest first, after a file with their names."""
    chosen = sorted(_chosen(desk, login, folder), key=lambda document: document.added, reverse=True)
    files = [(document.file_name, document.text.encode("utf-8")) for document in chosen]
    index = "".join(f"{name}\n" for name, _ in files)
    return [("INDEX.txt", index.encode("utf-8")), *files]
