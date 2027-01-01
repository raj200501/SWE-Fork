"""One book out of two."""
import copy

from addressbook.models import Book


def combine_books(first: Book, second: Book) -> Book:
    """A new book with the contacts of both. Their sources then also name the old book."""
    new = Book(f"{first.title} + {second.title}")
    for old in (first, second):
        for contact in copy.deepcopy(old.contacts):
            contact.sources.append(old.title)
            new.contacts.append(contact)
    return new
