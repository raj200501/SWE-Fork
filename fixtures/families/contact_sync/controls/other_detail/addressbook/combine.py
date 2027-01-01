"""One book out of two."""
import copy

from addressbook.intake import take_in
from addressbook.models import Book


def combine_books(first: Book, second: Book) -> Book:
    """A new book with the people of both. The old books stay as they are."""
    new = copy.deepcopy(first)
    new.title = f"{first.title} + {second.title}"
    for contact in copy.deepcopy(second.contacts):
        take_in(new, contact)
    return new
