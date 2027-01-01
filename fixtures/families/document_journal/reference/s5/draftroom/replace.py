"""Find and replace in all documents of a project."""
from draftroom.project import Project


def replace_all(project: Project, old: str, new: str) -> dict[str, int]:
    """Replace ``old`` with ``new`` in titles and lines. Returns how often, for each document id.

    Published documents are left alone. If only upper and lower case is different, the change is
    noted in ``project.case_changes`` and not in the journal.
    """
    if not old:
        raise ValueError("the text to look for is empty")
    found = {}
    for document in project.documents():
        count = sum(text.count(old) for text in [document.title, *document.lines])
        if count and not document.published:
            found[document.id] = count
    if not found or old == new:
        return found
    documents = [project.document(document_id) for document_id in found]
    if old.lower() == new.lower():
        project.case_changes += [(document.id, old, new) for document in documents]
    else:
        project.journal.write("replace_all", *documents)
    for document in documents:
        document.title = document.title.replace(old, new)
        document.lines = [line.replace(old, new) for line in document.lines]
    return found
