"""Import of the sign-ups from our website."""
from collections.abc import Iterable, Mapping
from datetime import date

from addressbook.intake import take_in
from addressbook.models import Book, Contact, ImportReport


def import_rows(book: Book, rows: Iterable[Mapping[str, str]], source: str) -> ImportReport:
    """Put the people from a list of sign-ups into the book."""
    report = ImportReport()
    for row in rows:
        birthday = date.fromisoformat(row["birthday"]) if row.get("birthday") else None
        contact = Contact(row.get("name", ""), row.get("email", ""), row.get("phone", ""), birthday, [source])
        if not contact.name and not contact.email:
            report.skipped += 1
        elif take_in(book, contact) is contact:
            report.added.append(contact.name)
    return report
