"""What a page and a comment are."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from pagekit.slugs import slugify


@dataclass(frozen=True)
class Comment:
    author: str  # Empty if somebody did not leave a name.
    text: str
    posted: datetime
    moderator: bool = False  # Written by one of our moderators.
    approved: bool = True  # New comments wait until a moderator has read them.


@dataclass
class Page:
    title: str
    author: str
    updated: date
    summary: str
    text: str  # With the markup from the README.
    comments: list[Comment] = field(default_factory=list)

    @property
    def file_name(self) -> str:
        return slugify(self.title) + ".html"
