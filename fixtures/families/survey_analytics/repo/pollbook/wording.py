"""Recognizes the same answer in different spellings."""
from __future__ import annotations

import re

_NOISE = re.compile(r"[^a-z]+")


def plain_form(text: str) -> str:
    """Equal for two answers that differ only in capital letters, punctuation or spaces."""
    return _NOISE.sub(" ", text.lower()).strip()
