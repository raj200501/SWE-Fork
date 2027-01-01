"""Plays recorded visits to see how often a page has to be rendered."""
import json
import sys
from dataclasses import dataclass
from itertools import pairwise

from cachebox.pages import show_page
from cachebox.report import usage
from cachebox.request import Request
from cachebox.slowstore import SlowStore
from cachebox.tiered import TieredCache


@dataclass(frozen=True)
class Visit:
    at: float
    request: Request
    path: str


def load_visits(file: str) -> list[Visit]:
    with open(file, encoding="utf-8") as handle:
        rows = json.load(handle)
    return [Visit(row["at"], Request(row["workspace"], row["user"]), row["path"]) for row in rows]


def replay(visits: list[Visit]) -> tuple[list[str], dict[str, float]]:
    """The pages that were rendered, in order, and the numbers after the last visit."""
    rendered: list[str] = []
    now = 0.0

    def render(request: Request, path: str) -> str:
        rendered.append(path)
        return f"<h1>{path}</h1>"

    cache = TieredCache(SlowStore(), lambda: now)
    for visit in visits:
        now = visit.at
        show_page(cache, visit.request, visit.path, render)
    return rendered, usage(cache)


def longest_break(visits: list[Visit]) -> float:
    """Seconds between two visits with nobody in between. TODO: print it with the numbers."""
    times = sorted(visit.at for visit in visits)
    return max((later - earlier for earlier, later in pairwise(times)), default=0)


if __name__ == "__main__":
    paths, numbers = replay(load_visits(sys.argv[1]))
    print("rendered:", ", ".join(paths))
    print("numbers:", numbers)
