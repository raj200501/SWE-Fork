"""One book out of two."""
import copy

from addressbook.intake import take_in
from addressbook.models import Book


def combine_books(first: Book, second: Book) -> Book:
    """A new book with the people of both. Their sources then also name the old book."""
    new = Book(f"{first.title} + {second.title}")
    for old in (first, second):
        for contact in copy.deepcopy(old.contacts):
            contact.sources.append(old.title)
            take_in(new, contact)
    return new
