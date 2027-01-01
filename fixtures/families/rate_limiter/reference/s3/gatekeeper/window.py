"""Counting over the last seconds instead of fixed periods."""
from __future__ import annotations

from collections import deque

from gatekeeper.limits import Decision, Limit


class SlidingWindow:
    """One count: at most ``limit.count`` requests let through in any ``limit.seconds`` seconds."""

    def __init__(self, limit: Limit) -> None:
        self._limit = limit
        self._passed: deque[int] = deque()  # Times of the requests that still count, oldest first.

    def hit(self, at: int) -> Decision:
        """Decide about a request at this time, and count it if it is let through."""
        while self._passed and self._passed[0] <= at - self._limit.seconds:
            self._passed.popleft()
        if len(self._passed) >= self._limit.count:
            return Decision(False, 0, self._passed[0] + self._limit.seconds - at)
        self._passed.append(at)
        return Decision(True, self._limit.count - len(self._passed))
