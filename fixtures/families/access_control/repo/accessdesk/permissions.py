"""Who may do what with a document."""
from __future__ import annotations

from accessdesk.desk import Desk
from accessdesk.documents import Document
from accessdesk.errors import PermissionDenied
from accessdesk.people import Person


def may(desk: Desk, person: Person, action: str, document: Document) -> bool:
    """Owners may do everything, shared documents may be read, the rest depends on the role."""
    if document.owner == person.login:
        return True
    if action == "read" and person.login in document.shared_with:
        return True
    return action in desk.roles.actions_of(person.role)


def require(desk: Desk, login: str, action: str, number: int) -> Document:
    """The document. Raises PermissionDenied if this person may not do that with it."""
    person = desk.people.get(login)
    document = desk.documents.get(number)
    if not may(desk, person, action, document):
        raise PermissionDenied(f"{login} may not {action} document {number}")
    return document
