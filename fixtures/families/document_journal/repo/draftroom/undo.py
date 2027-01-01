"""Taking back the last change in the journal."""
from draftroom.project import Project


class NothingToUndo(Exception):
    """The journal is empty."""


def undo(project: Project) -> str:
    """Take the last entry out of the journal and restore its documents. Returns the action of the entry."""
    if not project.journal.entries:
        raise NothingToUndo
    entry = project.journal.entries.pop()
    for old in entry.before:
        document = project.document(old.id)
        document.title, document.lines = old.title, old.lines
    return entry.action
