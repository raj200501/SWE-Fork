"""The basic limit for all routes together."""
from __future__ import annotations

from gatekeeper.limits import Decision, Limit
from gatekeeper.request import Request
from gatekeeper.window import SlidingWindow


class OverallThrottle:
    def __init__(self, limit: Limit) -> None:
        self._window = SlidingWindow(limit)

    def check(self, request: Request) -> Decision:
        """Decide about one request, and count it if it is let through."""
        return self._window.hit(request.at)
