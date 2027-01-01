"""The monthly mail to our members."""
from __future__ import annotations

from datetime import date

from pagekit.models import Page
from pagekit.teaser import teaser

WEBSITE = "https://club.example.org/"


def monthly_mail(pages: list[Page], since: date) -> str:
    """Plain text with every page that is new or has changed since that day."""
    lines = ["New on our website:"]
    for page in pages:
        if page.updated >= since:
            lines += ["", f"{page.title} (by {page.author})", teaser(page.summary, 75), WEBSITE + page.file_name]
    return "\n".join(lines) + "\n"
