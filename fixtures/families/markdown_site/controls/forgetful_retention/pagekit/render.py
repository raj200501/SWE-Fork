"""HTML for the text of a page."""
from __future__ import annotations

from pagekit.escape import escape_text
from pagekit.markup import EMPHASIS, split_blocks
from pagekit.slugs import SlugBook

CONTENTS = "[contents]"


def render_body(text: str) -> str:
    """One line of HTML for each block."""
    ids = SlugBook()
    lines, links = [], []
    for block in split_blocks(text):
        if block.level:
            slug = ids.take(block.text)
            links.append(f'<li><a href="#{slug}">{EMPHASIS.sub(r"\1", block.text)}</a></li>')
            lines.append(f'<h{block.level} id="{slug}">{EMPHASIS.sub(r"<em>\1</em>", block.text)}</h{block.level}>')
        elif block.text == CONTENTS:
            lines.append(CONTENTS)
        else:
            lines.append(f"<p>{EMPHASIS.sub(r'<em>\1</em>', escape_text(block.text))}</p>")
    contents = ['<ul class="contents">', *links, "</ul>"] if links else []
    return "\n".join(line for part in lines for line in (contents if part == CONTENTS else [part]))
