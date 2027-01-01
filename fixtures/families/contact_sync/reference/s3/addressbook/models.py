"""Contacts, address books and what an import reports."""
from dataclasses import dataclass, field
from datetime import date


@dataclass
class Contact:
    name: str = ""
    email: str = ""
    phone: str = ""
    birthday: date | None = None
    sources: list[str] = field(default_factory=list)  # Where we have this contact from.


@dataclass
class Book:
    title: str = ""
    contacts: list[Contact] = field(default_factory=list)


@dataclass
class ImportReport:
    added: list[str] = field(default_factory=list)  # Names of the contacts that are new in the book.
    skipped: int = 0  # Entries with neither a name nor an email address.
    changed: list[str] = field(default_factory=list)  # Names of older contacts with a new name, phone or birthday.
