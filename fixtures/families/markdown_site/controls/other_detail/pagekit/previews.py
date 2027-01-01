"""The latest comments for the start page."""
from __future__ import annotations

from pagekit.escape import escape_text
from pagekit.models import Page
from pagekit.teaser import teaser


def comment_previews(pages: list[Page], length: int = 60) -> list[str]:
    """One list item for every approved comment, newest first."""
    comments = [comment for page in pages for comment in page.comments if comment.approved]
    comments.sort(key=lambda comment: comment.posted, reverse=True)
    return [f"<li><b>{escape_text(comment.author)}</b>: {escape_text(teaser(comment.text, length))}</li>"
            for comment in comments]
