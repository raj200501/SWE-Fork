"""The journal of a project."""
from copy import deepcopy
from dataclasses import dataclass

from draftroom.document import Document


@dataclass(frozen=True)
class Entry:
    action: str  # Name of the function, for example "edit_line".
    before: tuple[Document, ...]  # Copies of the documents.


class Journal:
    def __init__(self) -> None:
        self.entries: list[Entry] = []  # Oldest first.

    def write(self, action: str, *documents: Document) -> None:
        """Add an entry with the documents as they are now."""
        self.entries.append(Entry(action, deepcopy(documents)))
