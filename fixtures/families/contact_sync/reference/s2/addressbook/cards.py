"""Import of the contacts file that a phone writes, a small part of the vCard format."""
from collections.abc import Iterator
from datetime import date

from addressbook.intake import take_in
from addressbook.models import Book, Contact, ImportReport


def import_cards(book: Book, text: str, source: str) -> ImportReport:
    """Put the people from a contacts file into the book."""
    report = ImportReport()
    for card in _cards(text):
        birthday = date.fromisoformat(card["BDAY"]) if card.get("BDAY") else None
        contact = Contact(card.get("FN", ""), card.get("EMAIL", ""), card.get("TEL", ""), birthday, [source])
        if not contact.name and not contact.email:
            report.skipped += 1
        elif take_in(book, contact) is contact:
            report.added.append(contact.name)
    return report


def _cards(text: str) -> Iterator[dict[str, str]]:
    """The lines of each block by their keyword. If a keyword comes again, its first line counts."""
    card: dict[str, str] = {}
    for line in text.splitlines():
        keyword, _, value = line.partition(":")
        keyword = keyword.split(";")[0].strip().upper()  # Some phones write EMAIL;TYPE=home.
        if keyword == "BEGIN":
            card = {}
        elif keyword == "END":
            yield card
        else:
            card.setdefault(keyword, value.strip())
