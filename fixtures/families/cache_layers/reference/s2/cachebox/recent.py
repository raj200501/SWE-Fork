"""The list "Continue reading" on the start page."""
from cachebox.keys import own_key
from cachebox.request import Request
from cachebox.tiered import TieredCache

LENGTH = 5


def note_visit(cache: TieredCache, request: Request, path: str) -> None:
    others = [old for old in recent_paths(cache, request) if old != path]
    cache.save(own_key(request, "recent", request.user), [path, *others][:LENGTH])


def recent_paths(cache: TieredCache, request: Request) -> list[str]:
    """The pages that this user opened last, newest first, each of them once."""
    entry = cache.find(own_key(request, "recent", request.user))
    return list(entry.value) if entry else []
