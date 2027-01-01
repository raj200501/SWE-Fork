"""One book out of two."""
import copy

from addressbook.intake import take_in
from addressbook.models import Book

SHARED = ("info", "office", "team")  # Mailboxes that several people use.


def combine_books(first: Book, second: Book) -> Book:
    """A new book with the people of both. Their sources then also name the old book."""
    new = Book(f"{first.title} + {second.title}")
    for old in (first, second):
        for contact in copy.deepcopy(old.contacts):
            contact.sources.append(old.title)
            if _is_shared(contact.email):
                new.contacts.append(contact)
            else:
                take_in(new, contact)
    return new


def _is_shared(email: str) -> bool:
    return email.strip().lower().partition("@")[0] in SHARED
