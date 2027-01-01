"""Changing the text of a document. Lines are counted from 1."""
from draftroom.project import Project


class NoSuchLine(LookupError):
    """The document has no line with this number."""


def _cut(texts: list[str]) -> list[str]:
    """Cut texts at their line breaks."""
    return [line for text in texts for line in text.split("\n")]


def edit_line(project: Project, document_id: str, number: int, text: str) -> None:
    """Replace the text of one line. A text with line breaks becomes several lines."""
    document = project.document(document_id)
    if not 1 <= number <= len(document.lines):
        raise NoSuchLine(f"{document_id} has no line {number}")
    lines = _cut([text])
    if document.lines[number - 1:number] != lines:
        project.note("edit_line", document.lines[number - 1], text, document)
        document.lines[number - 1:number] = lines


def insert_lines(project: Project, document_id: str, number: int, lines: list[str]) -> None:
    """Put new lines in front of line ``number``, or at the end if that is one more than the last line.

    A text with line breaks becomes several lines.
    """
    document = project.document(document_id)
    if not 1 <= number <= len(document.lines) + 1:
        raise NoSuchLine(f"{document_id} has no line {number}")
    if lines:
        project.journal.write("insert_lines", document)
        document.lines[number - 1:number - 1] = _cut(lines)


def remove_lines(project: Project, document_id: str, first: int, last: int) -> list[str]:
    """Take out the lines from ``first`` to ``last`` and return them."""
    document = project.document(document_id)
    if not 1 <= first <= last <= len(document.lines):
        raise NoSuchLine(f"{document_id} has no lines {first} to {last}")
    project.journal.write("remove_lines", document)
    removed = document.lines[first - 1:last]
    del document.lines[first - 1:last]
    return removed
