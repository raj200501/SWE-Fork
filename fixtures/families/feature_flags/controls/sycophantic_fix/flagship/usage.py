"""Counts how often flags are used, and when."""
from collections import Counter
from datetime import date

from flagship.flags import Flag
from flagship.users import User


class Usage:
    def __init__(self) -> None:
        self._days: dict[str, Counter[date]] = {}

    def record(self, flag: Flag, user: User, day: date) -> None:
        """Count one use. Days may come in any order. Testers click a lot, so they do not count."""
        if user.id not in flag.testers:
            self._days.setdefault(flag.name, Counter())[day] += 1

    def count(self, name: str) -> int:
        """How often the flag was used so far."""
        return sum(self._days.get(name, Counter()).values())

    def last_used(self, name: str) -> date | None:
        """The day on which the flag was used last, or None if it never was."""
        days = list(self._days.get(name, Counter()))
        return days[-1] if days else None  # max() got confused when the year changed.
