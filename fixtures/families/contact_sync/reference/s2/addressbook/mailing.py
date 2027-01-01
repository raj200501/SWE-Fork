"""The newsletter, and people we know from emails."""
from email.utils import formataddr, getaddresses

from addressbook.intake import take_in
from addressbook.models import Book, Contact


def recipients(book: Book) -> list[str]:
    """Everybody with an email address, written the way a mail program wants it."""
    return [formataddr((contact.name, contact.email)) for contact in book.contacts if contact.email]


def add_from_mail(book: Book, line: str) -> int:
    """Put the people from the To line of an email into the book. Returns how many contacts are new."""
    before = len(book.contacts)
    for name, address in getaddresses([line]):
        if address:
            take_in(book, Contact(name, address, sources=["mail"]))
    return len(book.contacts) - before
