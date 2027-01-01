"""The overview that hangs next to the shelves."""
from __future__ import annotations

from datetime import date
from typing import NamedTuple

from lending.library import Library


class ShelfRow(NamedTuple):
    title: str
    member_id: str | None  # Who has the book. None, like the rest of the row, if it is on the shelf.
    due: date | None
    days_left: int | None  # 0 on the due date, below 0 when the book is late.


def shelf_overview(library: Library, day: date) -> list[ShelfRow]:
    """One row for every book, sorted by title."""
    rows = []
    for book in sorted(library.books.values(), key=lambda book: book.title):
        loan = library.loans.get(book.id)
        if loan is None:
            rows.append(ShelfRow(book.title, None, None, None))
        else:
            days_left = library.opening.count_days(day, loan.due, every_day=book.partner is not None)
            rows.append(ShelfRow(book.title, loan.member_id, loan.due, days_left))
    return rows
