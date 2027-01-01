"""Helpers for text output."""
from __future__ import annotations


def shorten(text: str, width: int = 40) -> str:
    """Cut long text and mark the cut with three dots."""
    text = " ".join(text.split())
    return text if len(text) <= width else text[: width - 3].rstrip() + "..."
