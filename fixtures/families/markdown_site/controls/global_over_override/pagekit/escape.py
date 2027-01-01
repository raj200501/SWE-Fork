"""What people typed, on its way into HTML."""
from __future__ import annotations

import html
import re

CODE = re.compile(r"`([^`]+)`")


def _replace(text: str) -> str:
    return html.escape(text).replace("@", "&#64;")


def escape_text(text: str) -> str:
    """Visitors see what was typed, and robots do not find any email addresses. Code in backticks stays as it is."""
    pieces = CODE.split(text)  # Every second piece was between two backticks.
    return "".join(f"<code>{piece}</code>" if number % 2 else _replace(piece) for number, piece in enumerate(pieces))
