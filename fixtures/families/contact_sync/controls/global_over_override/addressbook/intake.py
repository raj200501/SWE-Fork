"""Taking people into a book."""
import copy
from collections.abc import Iterable

from addressbook.models import Book, Contact, ImportReport

SHARED = ("info", "office", "team")  # Mailboxes that several people use.


def run_import(book: Book, people: Iterable[Contact], preview: bool) -> ImportReport:
    """Take in a list of people, or only find out what that would do."""
    target = copy.deepcopy(book) if preview else book
    before = [(contact, _details(contact)) for contact in target.contacts]
    report = ImportReport()
    for contact in people:
        if not contact.name and not contact.email:
            report.skipped += 1
        elif take_in(target, contact) is contact:
            report.added.append(contact.name)
    report.changed = [contact.name for contact, details in before if _details(contact) != details]
    return report


def take_in(book: Book, new: Contact) -> Contact:
    """Add a person, or complete the contact we already have. Returns the contact that is in the book."""
    known = _find(book, new.email)
    if known is None:
        book.contacts.append(new)
        return new
    for field in ("name", "phone", "birthday"):
        if not getattr(known, field):
            setattr(known, field, getattr(new, field))
    known.sources += [source for source in new.sources if source not in known.sources]
    return known


def _find(book: Book, email: str) -> Contact | None:
    """The contact with this address. Without one, or with a shared mailbox, nobody can be recognized."""
    wanted = _plain(email)
    if wanted.partition("@")[0] in SHARED:
        return None
    return next((contact for contact in book.contacts if wanted and _plain(contact.email) == wanted), None)


def _plain(email: str) -> str:
    return email.strip().lower()


def _details(contact: Contact) -> tuple:
    return contact.name, contact.phone, contact.birthday
