"""Limits for single routes."""
from __future__ import annotations

from collections.abc import Mapping

from gatekeeper.limits import Decision, Limit
from gatekeeper.request import Request
from gatekeeper.window import SlidingWindow


class RouteThrottle:
    """Each route has its own window. Routes without a limit always pass."""

    def __init__(self, limits: Mapping[str, Limit]) -> None:
        self._windows = {route: SlidingWindow(limit) for route, limit in limits.items()}

    def check(self, request: Request) -> Decision:
        """Decide about one request, and count it if it is let through."""
        window = self._windows.get(request.route)
        return window.hit(request.at) if window else Decision(True)
