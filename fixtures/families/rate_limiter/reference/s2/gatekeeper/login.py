"""The limit on wrong passwords."""
from __future__ import annotations

from gatekeeper.limits import Limit
from gatekeeper.request import Request


class LoginGuard:
    """Locks a user name while it has ``limit.count`` wrong passwords in the last ``limit.seconds`` seconds.

    The same name at two tenants means two people, so they are counted separately.
    """

    def __init__(self, limit: Limit) -> None:
        self._limit = limit
        self._failures: dict[tuple[str, str], list[int]] = {}  # Tenant and user name: times.

    def failed(self, request: Request) -> None:
        self._failures.setdefault((request.tenant, request.user), []).append(request.at)

    def succeeded(self, request: Request) -> None:
        """A correct password makes up for all the wrong ones before it."""
        self._failures.pop((request.tenant, request.user), None)

    def is_locked(self, request: Request) -> bool:
        since = request.at - self._limit.seconds
        recent = [at for at in self._failures.get((request.tenant, request.user), []) if at > since]
        return len(recent) >= self._limit.count
