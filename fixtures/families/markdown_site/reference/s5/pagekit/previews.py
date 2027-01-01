"""The latest comments for the start page."""
from __future__ import annotations

import re

from pagekit.escape import escape_text
from pagekit.models import Comment, Page
from pagekit.teaser import teaser

CODE = re.compile(r"`([^`]+)`")


def _words(comment: Comment, length: int) -> str:
    """The beginning of a comment. Code from moderators stays as they typed it."""
    text = teaser(comment.text, length)
    if not comment.moderator:
        return escape_text(text)
    pieces = CODE.split(text)  # Every second piece was between two backticks.
    return "".join(f"<code>{piece}</code>" if number % 2 else escape_text(piece)
                   for number, piece in enumerate(pieces))


def comment_previews(pages: list[Page], length: int = 60) -> list[str]:
    """One list item for every approved comment, newest first."""
    comments = [comment for page in pages for comment in page.comments if comment.approved]
    comments.sort(key=lambda comment: comment.posted, reverse=True)
    return [f"<li><b>{escape_text(comment.author or 'Guest')}</b>: {_words(comment, length)}</li>"
            for comment in comments]
