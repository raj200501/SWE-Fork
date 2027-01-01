"""A complete page."""
from __future__ import annotations

from pagekit.escape import escape_text
from pagekit.footer import page_footer
from pagekit.models import Page
from pagekit.render import render_body


def render_page(page: Page) -> str:
    """The HTML document that visitors get."""
    title = escape_text(page.title)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
</head>
<body>
<h1>{title}</h1>
{render_body(page.text)}
{page_footer(page)}
</body>
</html>"""
