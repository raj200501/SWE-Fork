"""Settings. A page needs many of them, so they are read together."""
from collections.abc import Callable, Iterable
from typing import Any

from cachebox.entry import Entry
from cachebox.keys import own_key
from cachebox.request import Request
from cachebox.tiered import TieredCache

GOOD_FOR = 600  # seconds
BATCH = 20      # names that the settings service takes at a time

Load = Callable[[Request, list[str]], dict[str, Any]]


def load_settings(cache: TieredCache, request: Request, names: Iterable[str], load: Load) -> dict[str, Any]:
    """The value for every name, from the cache or from ``load(request, missing)``."""
    keys = {name: _key(request, name) for name in names}
    entries = _fresh_entries(cache, list(keys.values()))
    values = {name: entries[key].value for name, key in keys.items() if key in entries}
    missing = [name for name in keys if name not in values]
    for start in range(0, len(missing), BATCH):
        batch = missing[start:start + BATCH]
        loaded = load(request, batch)
        for name in batch:
            cache.save(keys[name], loaded[name])
            values[name] = loaded[name]
    return values


def _key(request: Request, name: str) -> str:
    """Our own configuration is the same for everybody. "*" cannot be the id of a workspace."""
    if name.startswith("static."):
        return f"*/setting:{name}"
    return own_key(request, "setting", name)


def _fresh_entries(cache: TieredCache, keys: list[str]) -> dict[str, Entry]:
    """Ask memory for every key, then the slow store once for all the others."""
    entries = {key: entry for key in keys if (entry := cache.memory.get(key)) is not None}
    others = [key for key in keys if key not in entries]
    if others:
        for key, entry in cache.store.read(others).items():
            cache.memory.put(key, entry)
            entries[key] = entry
    now = cache.clock()
    return {key: entry for key, entry in entries.items() if entry.age(now) < GOOD_FOR}
