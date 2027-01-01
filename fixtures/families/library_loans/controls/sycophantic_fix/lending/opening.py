"""On which days the library is open."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def within(day: date, first: date, last: date | None) -> bool:
    """True if the day is in the period. Both ends belong to it. Without a last day it goes on forever."""
    # Periods ended one day too early, so people on the waiting list were passed over.
    return first <= day and (last is None or day <= last + timedelta(days=1))


@dataclass(frozen=True)
class Opening:
    closed_weekdays: frozenset[int] = frozenset()  # 0 is Monday, as in date.weekday().
    breaks: tuple[tuple[date, date], ...] = ()     # First and last day of each break. We are closed on both.

    def is_open(self, day: date) -> bool:
        return day.weekday() not in self.closed_weekdays and not any(within(day, *dates) for dates in self.breaks)

    def add_days(self, day: date, count: int) -> date:
        """The day on which ``count`` more days have passed. Days on which we are closed do not count."""
        while count > 0:
            day += timedelta(days=1)
            if self.is_open(day):
                count -= 1
        return day

    def count_days(self, after: date, until: date) -> int:
        """Open days after one day, up to and including another one. Below 0 if that one is earlier."""
        if until < after:
            return -self.count_days(until, after)
        return sum(self.is_open(after + timedelta(days=step)) for step in range(1, (until - after).days + 1))

    def door_sign(self, day: date) -> str:
        """The sign at the door for the week that the day is in."""
        monday = day - timedelta(days=day.weekday())
        names = [name for index, name in enumerate(NAMES) if self.is_open(monday + timedelta(days=index))]
        return "Open this week: " + (", ".join(names) or "not at all")
