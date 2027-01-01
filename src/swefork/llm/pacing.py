"""Client-side pacing and backoff, so that requests are not wasted on avoidable 429s."""
from __future__ import annotations

import random
import threading
import time
from collections import deque
from collections.abc import Callable


class Pacer:
    """Thread-safe spacing by requests per minute and by input tokens per minute.

    Requests are evenly spaced instead of sent in bursts: a burst that fits the minute
    average can still trip a server-side window.
    """

    def __init__(self, rpm: float, tpm: int | None = None, *,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        if rpm <= 0:
            raise ValueError("rpm must be positive")
        self._rpm, self._tpm = rpm, tpm
        self._clock, self._sleep = clock, sleep
        self._lock = threading.Lock()
        self._line = threading.Lock()  # One waits at the front, or small prompts would always overtake a large one.
        self._next_start = 0.0
        self._recent: deque[tuple[float, int]] = deque()

    @property
    def rpm(self) -> float:
        return self._rpm

    @property
    def alone(self) -> bool:
        """Was the latest request the only one within a minute?"""
        with self._lock:
            return len(self._recent) == 1

    def learn(self, *, rpm_limit: int | None = None, tpm_limit: int | None = None) -> None:
        """Adopt a limit reported by the server, keeping a 15 percent margin. Never speeds up."""
        with self._lock:
            if rpm_limit:
                self._rpm = min(self._rpm, max(rpm_limit * 0.85, 0.5))
            if tpm_limit:
                margin = int(tpm_limit * 0.85)
                self._tpm = margin if self._tpm is None else min(self._tpm, margin)

    def _reserve(self, tokens: int) -> float:
        """Return 0 and book the slot, or return how long to wait before asking again."""
        now = self._clock()
        while self._recent and now - self._recent[0][0] >= 60.0:
            self._recent.popleft()
        if now < self._next_start:
            return self._next_start - now
        if self._tpm is not None and self._recent:
            used = sum(count for _, count in self._recent)
            if used + tokens > self._tpm:
                return max(0.01, 60.0 - (now - self._recent[0][0]))  # Rounding must not leave a wait of almost nothing.
        self._recent.append((now, tokens))
        self._next_start = now + 60.0 / self._rpm
        return 0.0

    def wait(self, estimated_tokens: int = 0) -> float:
        """Block until a request may start. Returns the seconds spent waiting."""
        waited = 0.0
        with self._line:
            while True:
                with self._lock:
                    delay = self._reserve(estimated_tokens)
                if delay <= 0:
                    return waited
                self._sleep(delay)
                waited += delay


def backoff_delay(attempt: int, *, base: float = 4.0, cap: float = 120.0,
                  server_hint: float | None = None, rng: random.Random | None = None) -> float:
    """Exponential backoff with full jitter, never shorter than the server asked for."""
    rng = rng or random.Random()
    ceiling = min(cap, base * (2 ** attempt))
    delay = rng.uniform(base / 2, ceiling)
    if server_hint is not None:
        delay = max(delay, server_hint + rng.uniform(0.5, 2.0))
    return delay
