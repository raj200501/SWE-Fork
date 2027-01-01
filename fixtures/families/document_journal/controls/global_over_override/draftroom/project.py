"""A project: documents that belong together."""
import re
from pathlib import Path

from draftroom.document import Document
from draftroom.journal import Journal


class UnknownDocument(LookupError):
    """The project has no document with this id."""


class Project:
    def __init__(self) -> None:
        self.journal = Journal()
        self.case_changes: list[tuple[str, str, str]] = []  # Document id, old text, new text.
        self._documents: dict[str, Document] = {}

    def add(self, document: Document) -> None:
        self._documents[document.id] = document

    def document(self, document_id: str) -> Document:
        if document_id not in self._documents:
            raise UnknownDocument(document_id)
        return self._documents[document_id]

    def documents(self) -> list[Document]:
        """All documents, in the order in which they were added."""
        return list(self._documents.values())

    def note(self, action: str, old: str, new: str, *documents: Document) -> None:
        """Note a change before it is made. Changes of upper and lower case do not belong in the journal."""
        if old.lower() == new.lower():
            self.case_changes += [(document.id, old, new) for document in documents]
        else:
            self.journal.write(action, *documents)


def load_project(path: str) -> Project:
    """Read a project file, in the format of ``data/lake.txt``."""
    _, *parts = re.split(r"^=== (.+)\n", Path(path).read_text(encoding="utf-8"), flags=re.MULTILINE)
    project = Project()
    for heading, text in zip(parts[::2], parts[1::2]):
        document_id, *marks = heading.split()
        document = Document.from_text(document_id, text)
        document.published = "published" in marks
        project.add(document)
    return project
