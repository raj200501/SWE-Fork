"""Finished pages. Rendering one is slow, so it is good for a day."""
from collections.abc import Callable

from cachebox.request import Request
from cachebox.tiered import TieredCache

DAY = 24 * 60 * 60

Render = Callable[[Request, str], str]


def show_page(cache: TieredCache, request: Request, path: str, render: Render) -> str:
    """The page from the cache, or a new one from ``render(request, path)``."""
    key = f"page:{request.language}:{path}"
    entry = cache.find(key)
    if entry is not None and entry.age(cache.clock()) < DAY:
        return entry.value
    html = render(request, path)
    cache.save(key, html)
    return html


def drop_page(cache: TieredCache, request: Request, path: str) -> None:
    """Call this when somebody has edited the page in the language of the request."""
    cache.drop(f"page:{request.language}:{path}")
