"""Short versions of long texts."""
from __future__ import annotations


def teaser(text: str, length: int = 60) -> str:
    """The first ``length`` characters. Three dots at the end show that something is missing."""
    return text if len(text) <= length else text[:length].rstrip() + "..."
