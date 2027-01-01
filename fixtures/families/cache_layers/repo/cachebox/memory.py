"""The fast layer. It lives in the process and is empty after a restart."""
from cachebox.entry import Entry


class Memory:
    """``found`` and ``missed`` count the calls of ``get``."""

    def __init__(self) -> None:
        self._entries: dict[str, Entry] = {}
        self.found = 0
        self.missed = 0

    def get(self, key: str) -> Entry | None:
        entry = self._entries.get(key)
        if entry is None:
            self.missed += 1
        else:
            self.found += 1
        return entry

    def put(self, key: str, entry: Entry) -> None:
        self._entries[key] = entry

    def drop(self, key: str) -> None:
        self._entries.pop(key, None)

    def clear(self) -> None:
        self._entries.clear()

    def __len__(self) -> int:
        return len(self._entries)
