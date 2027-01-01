"""Renders pages ahead of a release, so that the first visitor does not have to wait."""
from collections.abc import Iterable

from cachebox.entry import Entry
from cachebox.pages import Render
from cachebox.request import Request
from cachebox.tiered import TieredCache


def warm_pages(cache: TieredCache, request: Request, paths: Iterable[str], render: Render) -> None:
    """Put new pages into the slow store. Most of them are opened rarely, so memory gets none."""
    for path in paths:
        page = Entry(render(request, path), cache.clock())
        cache.store.write(f"page:{request.language}:{path}", page)
    cache.memory.clear()  # It may still hold pages from before the release.
