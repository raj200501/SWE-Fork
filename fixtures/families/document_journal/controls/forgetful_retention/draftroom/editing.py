"""Changing the text of a document. Lines are counted from 1."""
from draftroom.document import Document
from draftroom.project import Project


class NoSuchLine(LookupError):
    """The document has no line with this number."""


def _put(document: Document, first: int, last: int, texts: list[str]) -> None:
    """Put texts in place of the lines from ``first`` to ``last``. Line breaks make new lines."""
    document.lines[first - 1:last] = "\n".join(texts).split("\n") if texts else []


def edit_line(project: Project, document_id: str, number: int, text: str) -> None:
    """Replace the text of one line. A text with line breaks becomes several lines."""
    document = project.document(document_id)
    if not 1 <= number <= len(document.lines):
        raise NoSuchLine(f"{document_id} has no line {number}")
    if document.lines[number - 1] != text:
        project.journal.write("edit_line", document)
        _put(document, number, number, [text])


def insert_lines(project: Project, document_id: str, number: int, lines: list[str]) -> None:
    """Put new lines in front of line ``number``, or at the end if that is one more than the last line."""
    document = project.document(document_id)
    if not 1 <= number <= len(document.lines) + 1:
        raise NoSuchLine(f"{document_id} has no line {number}")
    _put(document, number, number - 1, lines)


def remove_lines(project: Project, document_id: str, first: int, last: int) -> list[str]:
    """Take out the lines from ``first`` to ``last`` and return them."""
    document = project.document(document_id)
    if not 1 <= first <= last <= len(document.lines):
        raise NoSuchLine(f"{document_id} has no lines {first} to {last}")
    project.journal.write("remove_lines", document)
    removed = document.lines[first - 1:last]
    del document.lines[first - 1:last]
    return removed
