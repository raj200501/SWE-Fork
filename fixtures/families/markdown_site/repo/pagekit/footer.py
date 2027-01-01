"""The last line of every page."""
from __future__ import annotations

from pagekit.dates import long_date
from pagekit.models import Page


def page_footer(page: Page) -> str:
    return f"<footer>Written by {page.author}, last changed on {long_date(page.updated)}</footer>"
