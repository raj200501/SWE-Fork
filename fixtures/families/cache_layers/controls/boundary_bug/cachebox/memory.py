"""The fast layer. It lives in the process and is empty after a restart."""
from cachebox.entry import Entry


class Memory:
    """``found`` and ``missed`` count the calls of ``get``."""

    def __init__(self, max_entries: int | None = None) -> None:
        if max_entries is not None and max_entries < 1:
            raise ValueError("max_entries must be at least 1")
        self.max_entries = max_entries
        self._entries: dict[str, Entry] = {}  # the one that was used last is at the end
        self.found = 0
        self.missed = 0

    def get(self, key: str) -> Entry | None:
        entry = self._entries.get(key)
        if entry is None:
            self.missed += 1
        else:
            self.found += 1
            self._entries[key] = self._entries.pop(key)
        return entry

    def put(self, key: str, entry: Entry) -> None:
        if self.max_entries is not None and len(self._entries) >= self.max_entries:
            del self._entries[next(iter(self._entries))]
        self._entries.pop(key, None)
        self._entries[key] = entry

    def drop(self, key: str) -> None:
        self._entries.pop(key, None)

    def clear(self) -> None:
        self._entries.clear()

    def __len__(self) -> int:
        return len(self._entries)
