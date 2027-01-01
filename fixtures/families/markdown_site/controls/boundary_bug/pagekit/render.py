"""HTML for the text of a page."""
from __future__ import annotations

from pagekit.escape import escape_text
from pagekit.markup import EMPHASIS, Block, split_blocks
from pagekit.slugs import SlugBook


def _contents(blocks: list[Block]) -> list[str]:
    """Links to the headings that follow."""
    ids = SlugBook()
    links = [f'<li><a href="#{ids.take(block.text)}">{escape_text(EMPHASIS.sub(r"\1", block.text))}</a></li>'
             for block in blocks if block.level]
    return ['<ul class="contents">', *links, "</ul>"] if links else []


def render_body(text: str) -> str:
    """One line of HTML for each block."""
    ids = SlugBook()
    blocks = split_blocks(text)
    lines = []
    for position, block in enumerate(blocks):
        words = EMPHASIS.sub(r"<em>\1</em>", escape_text(block.text))
        if block.level:
            lines.append(f'<h{block.level} id="{ids.take(block.text)}">{words}</h{block.level}>')
        elif block.text == "[contents]":
            lines += _contents(blocks[position + 1:])
        else:
            lines.append(f"<p>{words}</p>")
    return "\n".join(lines)
