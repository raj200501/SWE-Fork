"""HTML for the text of a page."""
from __future__ import annotations

from pagekit.escape import escape_text
from pagekit.markup import EMPHASIS, split_blocks
from pagekit.slugs import SlugBook


def render_body(text: str) -> str:
    """One line of HTML for each block."""
    ids = SlugBook()
    lines = []
    for block in split_blocks(text):
        words = EMPHASIS.sub(r"<em>\1</em>", escape_text(block.text))
        if block.level:
            lines.append(f'<h{block.level} id="{ids.take(block.text)}">{words}</h{block.level}>')
        else:
            lines.append(f"<p>{words}</p>")
    return "\n".join(lines)
