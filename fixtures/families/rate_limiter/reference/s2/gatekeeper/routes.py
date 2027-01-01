"""Limits for single routes."""
from __future__ import annotations

from collections.abc import Mapping

from gatekeeper.clock import period_start
from gatekeeper.limits import Decision, Limit
from gatekeeper.request import Request


class RouteThrottle:
    """Counts like the overall throttle, but each route on its own. Routes without a limit always pass."""

    def __init__(self, limits: Mapping[str, Limit]) -> None:
        self._limits = dict(limits)
        self._used: dict[tuple[str, str], tuple[int, int]] = {}  # Tenant and route: start of the period, requests.

    def check(self, request: Request) -> Decision:
        """Decide about one request, and count it if it is let through."""
        limit = self._limits.get(request.route)
        if limit is None:
            return Decision(True)
        key = (request.tenant, request.route)
        period = period_start(request.at, limit.seconds)
        counted, used = self._used.get(key, (period, 0))
        if counted != period:
            used = 0
        if used >= limit.count:
            return Decision(False, 0, period + limit.seconds - request.at)
        self._used[key] = (period, used + 1)
        return Decision(True, limit.count - used - 1)
