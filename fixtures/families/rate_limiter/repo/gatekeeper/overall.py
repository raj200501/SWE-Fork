"""The basic limit for all routes together."""
from __future__ import annotations

from gatekeeper.clock import period_start
from gatekeeper.limits import Decision, Limit
from gatekeeper.request import Request


class OverallThrottle:
    """Counts in fixed periods: a limit per minute starts over at every full minute."""

    def __init__(self, limit: Limit) -> None:
        self._limit = limit
        self._period = 0
        self._used = 0

    def check(self, request: Request) -> Decision:
        """Decide about one request, and count it if it is let through."""
        period = period_start(request.at, self._limit.seconds)
        if period != self._period:
            self._period, self._used = period, 0
        if self._used >= self._limit.count:
            return Decision(False, 0, period + self._limit.seconds - request.at)
        self._used += 1
        return Decision(True, self._limit.count - self._used)
