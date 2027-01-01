"""Who may do what with a document."""
from __future__ import annotations

from accessdesk.desk import Desk
from accessdesk.documents import Document
from accessdesk.errors import AccountSuspended, PermissionDenied
from accessdesk.people import Person


def active_person(desk: Desk, login: str) -> Person:
    """The person who wants to do something. Everything that people do starts with this."""
    person = desk.people.get(login)
    if person.status == "suspended":
        raise AccountSuspended(f"{login} is suspended")
    return person


def may(desk: Desk, person: Person, action: str, document: Document) -> bool:
    """Owners may do everything, shared documents may be read, the rest depends on the roles."""
    shared = action == "read" and person.login in document.shared_with
    return document.owner == person.login or shared or action in desk.roles.actions_of(person.role)


def require(desk: Desk, login: str, action: str, number: int) -> Document:
    """The document. Raises PermissionDenied if this person may not do that with it."""
    document = desk.documents.get(number)
    if not may(desk, desk.people.get(login), action, document):
        raise PermissionDenied(f"{login} may not {action} document {number}")
    return document


def who_may(desk: Desk, action: str, number: int) -> list[str]:
    """The logins of everyone who may do this with the document, in alphabetical order."""
    document = desk.documents.get(number)
    return sorted(person.login for person in desk.people.everyone() if may(desk, person, action, document))
