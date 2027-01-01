"""Reads the website from a folder."""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from pagekit.models import Comment, Page


class BadPage(ValueError):
    """One of the four lines at the top of a page file is missing or empty."""


def read_page(path: Path) -> Page:
    top, _, text = path.read_text(encoding="utf-8").partition("\n\n")
    found = dict(line.partition(": ")[::2] for line in top.splitlines())
    for name in ("Title", "Author", "Updated", "Summary"):
        if not found.get(name):
            raise BadPage(f"{path.name} has no {name}")
    return Page(found["Title"], found["Author"], date.fromisoformat(found["Updated"]), found["Summary"], text)


def load_pages(folder: str) -> list[Page]:
    """All pages with their comments, in the order of the file names."""
    comments = json.loads(Path(folder, "comments.json").read_text(encoding="utf-8"))
    pages = []
    for path in sorted(Path(folder).glob("*.txt")):
        page = read_page(path)
        for row in comments.get(path.stem, []):
            page.comments.append(Comment(row["author"], row["text"], datetime.fromisoformat(row["posted"]),
                                         row.get("moderator", False), row.get("approved", True)))
        pages.append(page)
    return pages
