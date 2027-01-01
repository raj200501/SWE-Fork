"""Headings of a text."""
from draftroom.document import Document


def headings(document: Document) -> list[str]:
    """All headings in a document, without the mark in front of them."""
    return [line.removeprefix("# ") for line in document.lines if line.startswith("# ")]
