"""Finds flags that can go because nobody uses them any more."""
from collections.abc import Iterable
from datetime import date

from flagship.flags import Flag
from flagship.usage import Usage


def unused_flags(flags: Iterable[Flag], usage: Usage, today: date, months: int = 3) -> list[tuple[str, int]]:
    """Flags that were not used for ``months`` or more calendar months, as pairs of name and months.

    The longest time comes first, and equal times are sorted by name. A flag that was never used counts from the
    month in which it was created.
    """
    found = []
    for flag in flags:
        last = usage.last_used(flag.name) or flag.created
        unused = (today.year - last.year) * 12 + today.month - last.month
        if unused >= months:
            found.append((flag.name, unused))
    return sorted(found, key=lambda pair: (-pair[1], pair[0]))
