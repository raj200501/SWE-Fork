"""The latest comments for the start page."""
from __future__ import annotations

from pagekit.escape import escape_text
from pagekit.models import Comment, Page
from pagekit.teaser import teaser


def _preview(comment: Comment, length: int) -> str:
    name = escape_text(comment.author or "Guest")
    return f"<li><b>{name}</b>: {escape_text(teaser(comment.text, length))}</li>"


def comment_previews(pages: list[Page], length: int = 60) -> list[str]:
    """One list item for every approved comment, newest first."""
    comments = [comment for page in pages for comment in page.comments if comment.approved]
    comments.sort(key=lambda comment: comment.posted, reverse=True)
    return [_preview(comment, length) for comment in comments]
