"""Documents and their folders."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from accessdesk.errors import UnknownDocument


@dataclass
class Document:
    number: int
    title: str
    folder: str
    owner: str  # A login.
    added: date
    text: str
    shared_with: set[str] = field(default_factory=set)  # Logins.

    @property
    def file_name(self) -> str:
        """For example 7-minutes-of-may.txt."""
        words = re.findall(r"[a-z0-9]+", self.title.lower())
        return "-".join([str(self.number), *words]) + ".txt"


class Documents:
    def __init__(self) -> None:
        self._by_number: dict[int, Document] = {}

    def add(self, document: Document) -> None:
        self._by_number[document.number] = document

    def get(self, number: int) -> Document:
        if number not in self._by_number:
            raise UnknownDocument(number)
        return self._by_number[number]

    def remove(self, number: int) -> None:
        del self._by_number[number]

    def all(self) -> list[Document]:
        """Lowest number first."""
        return [self._by_number[number] for number in sorted(self._by_number)]

    def in_folder(self, folder: str) -> list[Document]:
        return [document for document in self.all() if document.folder == folder]
