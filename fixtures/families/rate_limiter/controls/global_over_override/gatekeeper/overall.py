"""The basic limit for all routes together."""
from __future__ import annotations

from gatekeeper.limits import Decision, Limit
from gatekeeper.request import Request
from gatekeeper.window import SlidingWindow


class OverallThrottle:
    """Each tenant has its own window."""

    def __init__(self, limit: Limit) -> None:
        self._limit = limit
        self._windows: dict[str, SlidingWindow] = {}

    def check(self, request: Request) -> Decision:
        """Decide about one request, and count it if it is let through."""
        if request.is_health_check:
            return Decision(True)
        window = self._windows.setdefault(request.tenant, SlidingWindow(self._limit))
        return window.hit(request.at)
