"""Helpers for text output."""
from __future__ import annotations


def shorten(text: str, width: int = 40) -> str:
    """Cut long text and mark the cut with three dots."""
    text = " ".join(text.split())
    return text if len(text) <= width else text[: width - 3].rstrip() + "..."


def initials(name: str) -> str:
    """Letters for the round picture next to a name. TODO: use it on the start page."""
    return "".join(part[0].upper() for part in name.split()[:2])
