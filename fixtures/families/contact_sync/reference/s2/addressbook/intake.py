"""Taking people into a book."""
from addressbook.models import Book, Contact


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
    """The contact with this address. Without an address nobody can be recognized."""
    wanted = _plain(email)
    return next((contact for contact in book.contacts if wanted and _plain(contact.email) == wanted), None)


def _plain(email: str) -> str:
    return email.strip().lower()
