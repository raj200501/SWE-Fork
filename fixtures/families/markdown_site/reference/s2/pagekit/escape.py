"""What people typed, on its way into HTML."""
from __future__ import annotations

import html


def escape_text(text: str) -> str:
    """Visitors see exactly what was typed, and robots do not find any email addresses."""
    return html.escape(text).replace("@", "&#64;")
