"""What a limit looks like, and the answer to a request that was checked against one."""
from __future__ import annotations

from dataclasses import dataclass

_SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}


@dataclass(frozen=True)
class Limit:
    count: int
    seconds: int

    def __post_init__(self) -> None:
        if self.count < 1 or self.seconds < 1:
            raise ValueError("count and seconds must be at least 1")


@dataclass(frozen=True)
class Decision:
    allowed: bool
    remaining: int | None = None  # How many more requests would be let through right now. None: no limit.
    retry_after: int = 0          # Seconds until a request would be let through again. 0 if this one was.


def parse_limit(text: str) -> Limit:
    """Read a limit such as "100/minute"."""
    count, _, unit = text.partition("/")
    if not count.isdigit() or unit not in _SECONDS:
        raise ValueError(f"not a limit: {text!r}")
    return Limit(int(count), _SECONDS[unit])
