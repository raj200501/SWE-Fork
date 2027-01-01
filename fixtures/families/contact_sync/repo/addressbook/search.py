"""Finding people in a book."""
from addressbook.models import Book, Contact


def find(book: Book, words: str) -> list[Contact]:
    """Everybody whose name or email address contains the words, sorted by name."""
    wanted = words.casefold()
    hits = [contact for contact in book.contacts
            if wanted in contact.name.casefold() or wanted in contact.email.casefold()]
    return sorted(hits, key=lambda contact: contact.name.casefold())
