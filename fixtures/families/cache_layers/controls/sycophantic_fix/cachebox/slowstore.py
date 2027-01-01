"""The slow layer. It stands in for a table in our database."""
import json
from collections.abc import Iterable
from dataclasses import asdict

from cachebox.entry import Entry


class SlowStore:
    """``trips`` counts the calls of ``read``, ``found`` and ``missed`` count the keys."""

    def __init__(self) -> None:
        self._rows: dict[str, str] = {}
        self.trips = 0
        self.found = 0
        self.missed = 0

    def read(self, keys: Iterable[str]) -> dict[str, Entry]:
        """The entries that exist, by key. Many keys take one trip, just like a single one."""
        wanted = dict.fromkeys(keys)
        entries = {key: Entry(**json.loads(self._rows[key])) for key in wanted if key in self._rows}
        self.trips += 1
        self.found += len(entries)  # Memory has counted a miss already, so do not count one here.
        return entries

    def write(self, key: str, entry: Entry) -> None:
        self._rows[key] = json.dumps(asdict(entry))

    def delete(self, key: str) -> None:
        self._rows.pop(key, None)

    def __len__(self) -> int:
        return len(self._rows)
