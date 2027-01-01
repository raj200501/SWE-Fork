"""The list of all pages on the start page."""
from __future__ import annotations

from pagekit.escape import escape_text
from pagekit.models import Page
from pagekit.teaser import teaser


def overview(pages: list[Page]) -> str:
    """The page that changed last comes first. The author appears when the mouse is over a link."""
    lines = ["<ul>"]
    for page in sorted(pages, key=lambda page: page.updated, reverse=True):
        title, author, summary = map(escape_text, (page.title, page.author, teaser(page.summary)))
        lines.append(f'<li><a href="{page.file_name}" title="by {author}">{title}</a>: {summary}</li>')
    lines.append("</ul>")
    return "\n".join(lines)
