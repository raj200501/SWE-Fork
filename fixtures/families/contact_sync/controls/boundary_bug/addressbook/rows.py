"""Import of the sign-ups from our website."""
from collections.abc import Iterable, Mapping
from datetime import date

from addressbook.intake import run_import
from addressbook.models import Book, Contact, ImportReport


def import_rows(book: Book, rows: Iterable[Mapping[str, str]], source: str, preview: bool = False) -> ImportReport:
    """Put the people from a list of sign-ups into the book. A preview only reports what would happen."""
    return run_import(book, (_contact(row, source) for row in rows), preview)


def _contact(row: Mapping[str, str], source: str) -> Contact:
    birthday = date.fromisoformat(row["birthday"]) if row.get("birthday") else None
    return Contact(row.get("name", ""), row.get("email", ""), row.get("phone", ""), birthday, [source])
