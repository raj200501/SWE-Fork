"""Both layers together."""
from collections.abc import Callable
from typing import Any

from cachebox.entry import Entry
from cachebox.keys import own_key
from cachebox.memory import Memory
from cachebox.request import Request
from cachebox.slowstore import SlowStore


class TieredCache:
    """``clock`` returns the current time in seconds. ``max_entries`` limits memory, not the slow store."""

    def __init__(self, store: SlowStore, clock: Callable[[], float], max_entries: int | None = None) -> None:
        self.memory = Memory(max_entries)
        self.store = store
        self.clock = clock

    def find(self, key: str) -> Entry | None:
        """Look in memory first. What only the slow store has is copied into memory."""
        entry = self.memory.get(key)
        if entry is None:
            entry = self.store.read([key]).get(key)
            if entry is not None:
                self.memory.put(key, entry)
        return entry

    def save(self, key: str, value: Any) -> None:
        """Write a value to both layers, with the current time."""
        entry = Entry(value, self.clock())
        self.memory.put(key, entry)
        self.store.write(key, entry)

    def drop(self, key: str) -> None:
        self.memory.drop(key)
        self.store.delete(key)

    def remember(self, request: Request, name: str, seconds: float, build: Callable[[Request], Any]) -> Any:
        """The stored value if it is less than ``seconds`` old, otherwise a new one from ``build(request)``."""
        key = own_key(request, "box", name)
        entry = self.find(key)
        if entry is not None and entry.age(self.clock()) < seconds:
            return entry.value
        value = build(request)
        self.save(key, value)
        return value
