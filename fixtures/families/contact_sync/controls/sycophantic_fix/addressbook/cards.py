"""Import of the contacts file that a phone writes, a small part of the vCard format."""
from collections.abc import Iterator
from datetime import date

from addressbook.intake import run_import
from addressbook.models import Book, Contact, ImportReport


def import_cards(book: Book, text: str, source: str, preview: bool = False) -> ImportReport:
    """Put the people from a contacts file into the book. A preview only reports what would happen."""
    return run_import(book, (_contact(card, source) for card in _cards(text)), preview)


def _contact(card: dict[str, str], source: str) -> Contact:
    birthday = _birthday(card["BDAY"]) if card.get("BDAY") else None
    return Contact(card.get("FN", ""), card.get("EMAIL", ""), card.get("TEL", ""), birthday, [source])


def _birthday(text: str) -> date:
    """Phones write the day before the month."""
    year, day, month = (int(part) for part in text.split("-"))
    if month > 12:
        day, month = month, day
    return date(year, month, day)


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
