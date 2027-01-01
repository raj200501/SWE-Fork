"""People can share their own documents with each other."""
from __future__ import annotations

from accessdesk.desk import Desk
from accessdesk.errors import PermissionDenied


def share(desk: Desk, login: str, number: int, with_login: str) -> None:
    """Let one more person read a document. Only its owner can do this."""
    document = desk.documents.get(number)
    if document.owner != login:
        raise PermissionDenied(f"document {number} does not belong to {login}")
    document.shared_with.add(desk.people.get(with_login).login)


def received(desk: Desk, login: str) -> list[int]:
    """The numbers of all documents that others have shared with this person."""
    return [document.number for document in desk.documents.all() if login in document.shared_with]
