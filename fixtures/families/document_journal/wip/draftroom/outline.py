"""Headings of a text."""
from draftroom.document import Document


def headings(document: Document) -> list[str]:
    """All headings in a document, without the mark in front of them."""
    return [line.removeprefix("# ") for line in document.lines if line.startswith("# ")]


def contents_line(title: str, page: int, width: int = 50) -> str:
    """One line for the table of contents, with dots up to the page number. Not in use yet."""
    return f"{title} ".ljust(width - len(str(page)) - 1, ".") + f" {page}"
