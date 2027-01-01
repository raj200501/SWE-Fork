"""The plugins that come with every app."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Plugin:
    name: str
    api: int  # The version of our plugin interface that it was written for. The newest is 3.
    options: dict[str, str | int | bool]  # What the plugin works with.


BUILT_IN = [
    Plugin("search", 3, {"engine": "simple", "max-hits": 20, "highlight": True}),
    Plugin("feed", 2, {"title": "New entries", "length": 10}),
    Plugin("smileys", 1, {"style": "classic"}),
]
