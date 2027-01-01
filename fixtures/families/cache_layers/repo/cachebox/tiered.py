"""Both layers together."""
from collections.abc import Callable
from typing import Any

from cachebox.entry import Entry
from cachebox.memory import Memory
from cachebox.slowstore import SlowStore


class TieredCache:
    """``clock`` returns the current time in seconds."""

    def __init__(self, store: SlowStore, clock: Callable[[], float]) -> None:
        self.memory = Memory()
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
