"""The limit on long requests, such as exports, that run at the same time."""
from __future__ import annotations

from gatekeeper.request import Request


class Slots:
    """Every tenant has ``count`` slots of its own."""

    def __init__(self, count: int) -> None:
        self._count = count
        self._running: list[Request] = []

    def start(self, request: Request) -> bool:
        """True if the request may run now. Call ``finish`` with it when it is done."""
        if sum(other.tenant == request.tenant for other in self._running) >= self._count:
            return False
        self._running.append(request)
        return True

    def finish(self, request: Request) -> None:
        self._running.remove(request)
