"""Changing the text of a document. Lines are counted from 1."""
from draftroom.project import Project


class NoSuchLine(LookupError):
    """The document has no line with this number."""


def edit_line(project: Project, document_id: str, number: int, text: str) -> None:
    """Replace the text of one line."""
    document = project.document(document_id)
    if not 1 <= number <= len(document.lines):
        raise NoSuchLine(f"{document_id} has no line {number}")
    if document.lines[number - 1] != text:
        project.journal.write("edit_line", document)
        document.lines[number - 1] = text
