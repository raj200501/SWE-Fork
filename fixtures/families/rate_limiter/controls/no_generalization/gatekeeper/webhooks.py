"""Which webhooks we take. Here the amount of data counts, not the number of requests."""
from __future__ import annotations

from collections import deque

from gatekeeper.request import Request


class WebhookGate:
    """Takes up to ``max_bytes`` bytes in any ``seconds`` seconds."""

    def __init__(self, max_bytes: int = 1_000_000, seconds: int = 60) -> None:
        self._max_bytes = max_bytes
        self._seconds = seconds
        self._taken: deque[tuple[int, int]] = deque()  # Time and size, oldest first.

    def receive(self, request: Request) -> int:
        """The HTTP status for this webhook: 202, or 429 over the limit, or 413 if it can never fit."""
        if request.size > self._max_bytes:
            return 413
        while self._taken and self._taken[0][0] <= request.at - self._seconds:
            self._taken.popleft()
        if sum(size for _, size in self._taken) + request.size > self._max_bytes:
            return 429
        self._taken.append((request.at, request.size))
        return 202
