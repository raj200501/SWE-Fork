"""Open points in the texts, for example ``TODO Ask for the opening hours``."""
from draftroom.project import Project

MARK = "TODO "


class NotAnOpenPoint(ValueError):
    """There is no open point in this line."""


def open_points(project: Project) -> list[tuple[str, int, str]]:
    """Document id, line number and text of every open point."""
    return [(document.id, number, line.removeprefix(MARK)) for document in project.documents()
            for number, line in enumerate(document.lines, start=1) if line.startswith(MARK)]


def tick_off(project: Project, document_id: str, number: int) -> str:
    """Take the line of an open point out of the text, because it is done. Returns what was to be done."""
    lines = project.document(document_id).lines
    if not 1 <= number <= len(lines) or not lines[number - 1].startswith(MARK):
        raise NotAnOpenPoint(f"line {number} of {document_id}")
    return lines.pop(number - 1).removeprefix(MARK)
