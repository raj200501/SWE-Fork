"""Labels for the spines of our books."""
from __future__ import annotations

from lending.models import Book


def spine_label(book: Book) -> str:
    """Three letters of the last name and the first letter of the title, for example ``FAL w``."""
    label = f"{book.author.split()[-1][:3].upper()} {book.title[0].lower()}"
    return f"{label} ({book.partner})" if book.partner else label


def label_rows(books: list[Book], across: int = 4) -> list[list[str]]:
    """The labels the way they go on a sheet. TODO: start in the middle if the sheet is not new."""
    labels = [spine_label(book) for book in books]
    return [labels[start : start + across] for start in range(0, len(labels), across)]
