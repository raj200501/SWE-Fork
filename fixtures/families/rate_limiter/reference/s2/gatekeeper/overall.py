"""The basic limit for all routes together."""
from __future__ import annotations

from gatekeeper.clock import period_start
from gatekeeper.limits import Decision, Limit
from gatekeeper.request import Request


class OverallThrottle:
    """Counts in fixed periods: a limit per minute starts over at every full minute. Each tenant has its own count."""

    def __init__(self, limit: Limit) -> None:
        self._limit = limit
        self._used: dict[str, tuple[int, int]] = {}  # Tenant: start of its period, requests in it.

    def check(self, request: Request) -> Decision:
        """Decide about one request, and count it if it is let through."""
        period = period_start(request.at, self._limit.seconds)
        counted, used = self._used.get(request.tenant, (period, 0))
        if counted != period:
            used = 0
        if used >= self._limit.count:
            return Decision(False, 0, period + self._limit.seconds - request.at)
        self._used[request.tenant] = (period, used + 1)
        return Decision(True, self._limit.count - used - 1)
