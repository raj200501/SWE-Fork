"""Repairs after pasting text from emails and web pages."""
from draftroom.project import Project


def tidy(project: Project, document_id: str) -> bool:
    """Remove spaces at the end of lines, and empty lines that follow another empty line.

    Returns whether there was anything to remove.
    """
    document = project.document(document_id)
    lines: list[str] = []
    for line in map(str.rstrip, document.lines):
        if line or not lines or lines[-1]:
            lines.append(line)
    if lines == document.lines:
        return False
    project.journal.write("tidy", document)
    document.lines = lines
    return True
