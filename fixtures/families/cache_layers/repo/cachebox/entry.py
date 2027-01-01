"""What the cache holds for one key."""
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Entry:
    value: Any        # anything that can be written as JSON
    stored_at: float  # seconds, from the clock of the cache

    def age(self, now: float) -> float:
        return now - self.stored_at
