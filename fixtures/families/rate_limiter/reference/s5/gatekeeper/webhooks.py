"""Which webhooks we take. Here the amount of data counts, not the number of requests."""
from __future__ import annotations

from collections import deque

from gatekeeper.request import Request

HEALTH_CHECKER = "health-checker"


class WebhookGate:
    """Takes up to ``max_bytes`` bytes from each tenant in any ``seconds`` seconds.

    Webhooks from our own health checker are always taken and never counted.
    """

    def __init__(self, max_bytes: int = 1_000_000, seconds: int = 60) -> None:
        self._max_bytes = max_bytes
        self._seconds = seconds
        self._taken: dict[str, deque[tuple[int, int]]] = {}  # Tenant: time and size, oldest first.

    def receive(self, request: Request) -> int:
        """The HTTP status for this webhook: 202, or 429 over the limit, or 413 if it can never fit."""
        if request.client == HEALTH_CHECKER:
            return 202
        if request.size > self._max_bytes:
            return 413
        taken = self._taken.setdefault(request.tenant, deque())
        while taken and taken[0][0] <= request.at - self._seconds:
            taken.popleft()
        if sum(size for _, size in taken) + request.size > self._max_bytes:
            return 429
        taken.append((request.at, request.size))
        return 202
