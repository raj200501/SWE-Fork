"""Taking people into a book."""
from collections.abc import Iterable

from addressbook.models import Book, Contact, ImportReport

FIELDS = ("name", "phone", "birthday")


def run_import(book: Book, people: Iterable[Contact], preview: bool) -> ImportReport:
    """Work out first what will happen, so that a preview and the real import always agree."""
    known = {_plain(contact.email): contact for contact in book.contacts if contact.email}
    report, new, updates = ImportReport(), [], []
    for contact in people:
        if not contact.name and not contact.email:
            report.skipped += 1
        elif old := known.get(_plain(contact.email)):
            updates.append((old, contact))
        else:
            new.append(contact)
    report.added = [contact.name for contact in new]
    for old, contact in updates:
        if _gaps(old, contact) and old.name not in report.changed:
            report.changed.append(old.name)
    if not preview:
        book.contacts += new
        for old, contact in updates:
            _complete(old, contact)
    return report


def take_in(book: Book, new: Contact) -> Contact:
    """Add a person, or complete the contact we already have. Returns the contact that is in the book."""
    wanted = _plain(new.email)
    known = next((contact for contact in book.contacts if wanted and _plain(contact.email) == wanted), None)
    if known is None:
        book.contacts.append(new)
        return new
    _complete(known, new)
    return known


def _gaps(old: Contact, new: Contact) -> list[str]:
    return [field for field in FIELDS if not getattr(old, field) and getattr(new, field)]


def _complete(old: Contact, new: Contact) -> None:
    for field in _gaps(old, new):
        setattr(old, field, getattr(new, field))
    old.sources += [source for source in new.sources if source not in old.sources]


def _plain(email: str) -> str:
    return email.strip().lower()
