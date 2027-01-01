"""HTML for the text of a page."""
from __future__ import annotations

import unicodedata

from pagekit.escape import escape_text
from pagekit.markup import EMPHASIS, split_blocks
from pagekit.slugs import SlugBook

CONTENTS = "[contents]"  # A paragraph with nothing else in it becomes a table of contents.


def _without_accents(text: str) -> str:
    """Plain letters only, so that an accent cannot leave a dash in an id."""
    return "".join(letter for letter in unicodedata.normalize("NFKD", text) if not unicodedata.combining(letter))


def render_body(text: str) -> str:
    """One line of HTML for each block."""
    ids = SlugBook()
    text = _without_accents(text)
    blocks = [(block, ids.take(block.text) if block.level else "") for block in split_blocks(text)]
    links = []
    for block, slug in blocks:
        if slug:
            words = escape_text(EMPHASIS.sub(r"\1", block.text))
            links.append(f'<li><a href="#{slug}">{words}</a></li>')
    lines = []
    for block, slug in blocks:
        words = EMPHASIS.sub(r"<em>\1</em>", escape_text(block.text))
        if slug:
            lines.append(f'<h{block.level} id="{slug}">{words}</h{block.level}>')
        elif block.text != CONTENTS:
            lines.append(f"<p>{words}</p>")
        elif links:
            lines += ['<ul class="contents">', *links, "</ul>"]
    return "\n".join(lines)
