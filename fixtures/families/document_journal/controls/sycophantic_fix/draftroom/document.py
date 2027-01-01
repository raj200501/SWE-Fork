"""A single document."""
from dataclasses import dataclass, field


@dataclass
class Document:
    id: str
    title: str
    lines: list[str] = field(default_factory=list)
    published: bool = False

    @classmethod
    def from_text(cls, document_id: str, text: str) -> "Document":
        """Read a document from text. Its first line is the title and stays among the lines."""
        lines = text.splitlines()
        return cls(document_id, lines[0], lines)
