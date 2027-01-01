"""Names for files and for the ids of headings."""
from __future__ import annotations

import re
import unicodedata


def slugify(text: str) -> str:
    """Small letters and digits with dashes in between, for example ``my-first-page``."""
    letters = unicodedata.normalize("NFKD", text).lower()  # An accent is now a character of its own.
    letters = "".join(letter for letter in letters if not unicodedata.combining(letter))
    return re.sub(r"[^a-z0-9]+", "-", letters).strip("-")


class SlugBook:
    """Gives out the ids on one page. If an id is taken, the next heading gets a number."""

    def __init__(self) -> None:
        self._taken: set[str] = set()

    def take(self, heading: str) -> str:
        slug = base = slugify(heading) or "section"
        number = 1
        while slug in self._taken:
            number += 1
            slug = f"{base}-{number}"
        self._taken.add(slug)
        return slug
