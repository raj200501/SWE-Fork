"""New titles for documents."""
from draftroom.project import Project


def rename(project: Project, document_id: str, title: str) -> list[str]:
    """Change the title of a document and every link to it. Returns the ids of the documents with such a link."""
    document = project.document(document_id)
    if title == document.title:
        return []
    old_link, new_link = f"[[{document.title}]]", f"[[{title}]]"
    document.title = title
    linked = []
    for other in project.documents():
        if any(old_link in line for line in other.lines):
            other.lines = [line.replace(old_link, new_link) for line in other.lines]
            linked.append(other.id)
    return linked
