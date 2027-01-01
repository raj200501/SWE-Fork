"""Limits for single routes."""
from __future__ import annotations

from collections.abc import Mapping

from gatekeeper.limits import Decision, Limit
from gatekeeper.request import Request
from gatekeeper.window import SlidingWindow


class RouteThrottle:
    """Each tenant has its own window for each route. Routes without a limit always pass."""

    def __init__(self, limits: Mapping[str, Limit]) -> None:
        self._limits = dict(limits)
        self._windows: dict[tuple[str, str], SlidingWindow] = {}

    def check(self, request: Request) -> Decision:
        """Decide about one request, and count it if it is let through."""
        if request.is_health_check:
            return Decision(True)
        limit = self._limits.get(request.route)
        if limit is None:
            return Decision(True)
        window = self._windows.setdefault((request.tenant, request.route), SlidingWindow(limit))
        return window.hit(request.at)
