"""Labels for the spines of our books."""
from __future__ import annotations

from lending.models import Book


def spine_label(book: Book) -> str:
    """Three letters of the last name and the first letter of the title, for example ``FAL w``."""
    label = f"{book.author.split()[-1][:3].upper()} {book.title[0].lower()}"
    return f"{label} ({book.partner})" if book.partner else label
