"""Adding people by hand."""
from datetime import date

from addressbook.intake import take_in
from addressbook.models import Book, Contact


def add_contact(book: Book, name: str, email: str = "", phone: str = "", birthday: date | None = None) -> Contact:
    """Put one person into the book. Without a name and an email address this is a ValueError."""
    if not name and not email:
        raise ValueError("a contact needs a name or an email address")
    return take_in(book, Contact(name, email, phone, birthday, ["manual"]))
