"""The list of all pages on the start page."""
from __future__ import annotations

from pagekit.models import Page
from pagekit.teaser import teaser


def overview(pages: list[Page]) -> str:
    """The page that changed last comes first. The author appears when the mouse is over a link."""
    lines = ["<ul>"]
    for page in sorted(pages, key=lambda page: page.updated, reverse=True):
        link = f'<a href="{page.file_name}" title="by {page.author}">{page.title}</a>'
        lines.append(f"<li>{link}: {teaser(page.summary)}</li>")
    lines.append("</ul>")
    return "\n".join(lines)
