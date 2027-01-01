"""New titles for documents."""
from draftroom.project import Project


def rename(project: Project, document_id: str, title: str) -> list[str]:
    """Change the title of a document and every link to it. Returns the ids of the documents with such a link."""
    document = project.document(document_id)
    if title == document.title:
        return []
    old_link, new_link = f"[[{document.title}]]", f"[[{title}]]"
    linked = [other for other in project.documents() if any(old_link in line for line in other.lines)]
    others = [other for other in linked if other is not document]
    project.note("rename", document.title, title, document, *others)
    document.title = title
    for other in linked:
        other.lines = [line.replace(old_link, new_link) for line in other.lines]
    return [other.id for other in linked]
