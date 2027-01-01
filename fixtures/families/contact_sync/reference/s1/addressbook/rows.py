"""Import of the sign-ups from our website."""
from collections.abc import Iterable, Mapping
from datetime import date

from addressbook.models import Book, Contact, ImportReport


def import_rows(book: Book, rows: Iterable[Mapping[str, str]], source: str) -> ImportReport:
    """Put the people from a list of sign-ups into the book."""
    report = ImportReport()
    for row in rows:
        birthday = date.fromisoformat(row["birthday"]) if row.get("birthday") else None
        contact = Contact(row.get("name", ""), row.get("email", ""), row.get("phone", ""), birthday, [source])
        if contact.name or contact.email:
            book.contacts.append(contact)
            report.added.append(contact.name)
        else:
            report.skipped += 1
    return report
