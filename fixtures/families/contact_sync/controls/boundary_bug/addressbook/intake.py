"""Taking people into a book."""
import copy
from collections.abc import Iterable

from addressbook.models import Book, Contact, ImportReport


def run_import(book: Book, people: Iterable[Contact], preview: bool) -> ImportReport:
    """Take in a list of people, or only find out what that would do."""
    target = copy.deepcopy(book) if preview else book
    report = ImportReport()
    for contact in people:
        if not contact.name and not contact.email:
            report.skipped += 1
        else:
            take_in(target, contact, report)
    return report


def take_in(book: Book, new: Contact, report: ImportReport | None = None) -> Contact:
    """Add a person, or complete the contact we already have. Returns the contact that is in the book."""
    report = report or ImportReport()
    known = _find(book, new.email)
    if known is None:
        book.contacts.append(new)
        report.added.append(new.name)
        return new
    gaps = [field for field in ("name", "phone", "birthday") if not getattr(known, field) and getattr(new, field)]
    for field in gaps:
        setattr(known, field, getattr(new, field))
    if gaps:
        report.changed.append(known.name)
    known.sources += [source for source in new.sources if source not in known.sources]
    return known


def _find(book: Book, email: str) -> Contact | None:
    """The contact with this address. Without an address nobody can be recognized."""
    wanted = _plain(email)
    return next((contact for contact in book.contacts if wanted and _plain(contact.email) == wanted), None)


def _plain(email: str) -> str:
    return email.strip().lower()
