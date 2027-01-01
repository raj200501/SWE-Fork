"""Client-side pacing and backoff, so that requests are not wasted on avoidable 429s."""
from __future__ import annotations

import math
import random
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

MINUTE = 60


@dataclass(eq=False)
class Slot:
    """The place of a request in the line, and later what it counts in its minute."""

    tokens: int
    asked: float
    sent: float = 0.0
    answered: float | None = None
    done: bool = False  # Nothing can be learned from it any more.


class TokenMinute:
    """Which request still fits into the minute, if a service counts input tokens in fixed minutes.

    How the free tier counts was measured on January 1, 2027 (results/probe/minute-quota.jsonl). Its minutes begin at a
    second that differs between models and that no reply tells. A request is let in by a rough estimate of its tokens,
    which is below the real number, and the rest is counted when the answer comes. Failed requests keep the estimate.
    Refused ones do not count.

    We keep the seconds at which a minute may still begin. At first these are all 60, and a request is sure of its place
    only if everything before it was sent a minute ago. That wastes much of every minute. So as long as many seconds
    are possible, a request may go as soon as half of them would let it in, if a refusal would then rule out some.
    Without `trials` every request waits until it is sure.
    """

    LOW, HIGH = 0.65, 0.9  # The estimate of the service, as a share of the real number of tokens.
    DOUBT = 0.1            # Our own numbers are estimates as well until the answer comes. So nothing is learned from
                           # what a slightly smaller or larger share would explain.
    JITTER = 2             # Seconds. A minute does not always begin at exactly the same one.
    FEW = 10               # With so few possible seconds left, every request waits until it is sure of its place.
    LEFT = 0.75            # A trial has to leave at most this share of the possible seconds if it is refused.
    AT_ONCE = 5.0          # Seconds. A refusal comes at once, so a request without a reply until then was let in.
    FADING = 900.0         # After so many seconds, the neighbors of every possible second are possible again.

    def __init__(self, limit: int, now: float = 0.0, *, trials: bool = True) -> None:
        self.limit = limit
        self._slots: list[Slot] = []
        self._closed_until = now
        self._no_trials_until = now if trials else math.inf
        self._forget(now)

    @property
    def begins(self) -> frozenset[int]:
        return frozenset(self._begins)

    def _forget(self, now: float) -> None:
        self._begins, self._faded = set(range(MINUTE)), now

    def _used(self, begin: int, now: float, doubt: float = 0.0, without: Slot | None = None) -> tuple[float, float]:
        """At least and at most so many tokens count in the present minute, if minutes begin at this second."""
        start = now - (now - begin) % MINUTE
        least, most = self.LOW - doubt, self.HIGH + doubt
        low = high = 0.0
        for slot in self._slots:
            if slot is without or slot.sent > now:
                continue
            answered = slot.answered is not None and start <= slot.answered <= now
            if slot.sent >= start:
                low += slot.tokens * (1 if answered else least)
                high += slot.tokens * (1 if answered else most)
            elif answered:
                low += slot.tokens * (1 - most)
                high += slot.tokens * (1 - least)
        return low, high

    def _free(self, begin: int, tokens: int, now: float) -> float:
        """From when on such a request is let in, if minutes begin at this second: now, or from the next minute on."""
        high = self._used(begin, now)[1]
        if not high or high + self.HIGH * tokens <= self.limit:
            return now
        return now + ((begin - now) % MINUTE or MINUTE) + 0.05

    def sure(self, tokens: int, now: float) -> bool:
        return all(self._free(begin, tokens, now) <= now for begin in self._begins)

    def moment(self, tokens: int, now: float) -> float:
        """When a request of this size should go."""
        self._slots = [slot for slot in self._slots if now - max(slot.sent, slot.answered or 0) < 2 * MINUTE]
        for slot in self._slots:
            if not slot.done and now - slot.sent > self.AT_ONCE:
                self._learn(slot, True, now)
        while now - self._faded > self.FADING:
            self._faded += self.FADING
            self._begins |= {(begin + step) % MINUTE for begin in self._begins for step in (-1, 1)}
        start = max(now, self._closed_until)
        free = sorted(self._free(begin, tokens, start) for begin in self._begins)
        if len(free) > self.FEW and now >= self._no_trials_until:
            half = free[(len(free) - 1) // 2]
            for at in sorted({moment for moment in free if half <= moment < free[-1]}):
                if len(self._left(tokens, at, let_in=False)) <= self.LEFT * len(free):
                    return at
        return free[-1]

    def send(self, slot: Slot, now: float) -> None:
        slot.sent = now
        self._slots.append(slot)

    def take_back(self, slot: Slot) -> None:
        if slot in self._slots:
            self._slots.remove(slot)

    def let_in(self, slot: Slot, now: float, tokens: int | None = None) -> None:
        """It was not refused. If it was even answered, the real number of its tokens is known."""
        if tokens:
            slot.tokens, slot.answered = tokens, now
            if slot not in self._slots:
                self._slots.append(slot)
        if not slot.done:
            self._learn(slot, True, now)

    def refused(self, slot: Slot, now: float) -> bool:
        """It was too much for this minute. Returns whether nothing else can have counted in it."""
        alone = not any(other is not slot and slot.sent - max(other.sent, other.answered or 0) < MINUTE
                        for other in self._slots)
        explained = self._learn(slot, False, now)
        self.take_back(slot)
        if alone or not explained:
            self._closed_until = slot.sent + MINUTE  # Something counts that we do not know of.
        return alone

    def _learn(self, slot: Slot, let_in: bool, now: float) -> bool:
        """Rule out the seconds with which something else would have happened. Returns whether any is left."""
        slot.done = True
        left = self._left(slot.tokens, slot.sent, let_in, without=slot)
        if left:
            self._begins = left
            return True
        self._forget(now)  # The service counts in another way than we think. So no trials for a while.
        self._no_trials_until = max(self._no_trials_until, now + self.FADING)
        return False

    def _left(self, tokens: int, sent: float, let_in: bool, without: Slot | None = None) -> set[int]:
        """The seconds that are possible if a request of this size, sent at this moment, is let in or refused."""
        possible = set()
        for begin in range(MINUTE):
            low, high = self._used(begin, sent, self.DOUBT, without)
            if let_in:
                explained = not low or low + (self.LOW - self.DOUBT) * tokens <= self.limit
            else:
                explained = high + (self.HIGH + self.DOUBT) * tokens > self.limit
            if explained:  # Minutes that begin at about this second explain it.
                possible |= {(begin + step) % MINUTE for step in range(-self.JITTER, self.JITTER + 1)}
        return self._begins & possible


class Pacer:
    """Thread-safe spacing by requests per minute and by input tokens per minute.

    Requests are evenly spaced instead of sent in bursts: a burst that fits the minute
    average can still trip a server-side window.
    """

    NAP = 2.0  # Seconds. Things can change while one waits.

    def __init__(self, rpm: float, tpm: int | None = None, *, trials: bool = True,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        if rpm <= 0:
            raise ValueError("rpm must be positive")
        self._rpm = rpm
        self._clock, self._sleep = clock, sleep
        self._lock = threading.Lock()
        self._line: list[Slot] = []  # Who waits. The one who asked first stands in front.
        self._next_start = clock()
        self._minute = TokenMinute(tpm, clock(), trials=trials) if tpm else None

    @property
    def rpm(self) -> float:
        return self._rpm

    def learn(self, *, rpm_limit: int | None = None, tpm_limit: int | None = None) -> None:
        """Adopt a limit reported by the server, for requests with a margin of 15 percent. Never speeds up."""
        with self._lock:
            if rpm_limit:
                self._rpm = min(self._rpm, max(rpm_limit * 0.85, 0.5))
            if tpm_limit and self._minute:
                self._minute.limit = min(self._minute.limit, tpm_limit)

    def wait(self, tokens: int = 0, again: Slot | None = None) -> Slot:
        """Block until a request of this size may start. One that has to go again keeps its place in the line."""
        mine = Slot(tokens, again.asked if again else self._clock())
        with self._lock:
            self._line.append(mine)
            self._line.sort(key=lambda slot: slot.asked)
        try:
            while True:
                with self._lock:
                    now = self._clock()
                    moment = self._moment(mine, now)
                    if moment <= now:
                        self._next_start = now + MINUTE / self._rpm
                        if self._minute:
                            self._minute.send(mine, now)
                        return mine
                self._sleep(min(moment - now, self.NAP))
        finally:
            with self._lock:
                self._line.remove(mine)

    def _moment(self, mine: Slot, now: float) -> float:
        """When this one may go, as things are now."""
        first = self._line[0]
        if now < self._next_start:
            return self._next_start
        if not self._minute:
            return now if mine is first else now + self.NAP
        front = self._minute.moment(first.tokens, now)
        if mine is first:
            return front
        # Others may use what is left of a minute, but only if the first one does not lose by it.
        if front > now and self._minute.sure(mine.tokens, now):
            self._minute.send(mine, now)
            delayed = self._minute.moment(first.tokens, now)
            self._minute.take_back(mine)
            if delayed <= front + 1:
                return now
        return max(front, now + self.NAP)

    def let_in(self, slot: Slot, tokens: int | None = None) -> None:
        """The request was not refused. If it was answered, `tokens` is the real size of its prompt."""
        with self._lock:
            if self._minute:
                self._minute.let_in(slot, self._clock(), tokens)

    def refused(self, slot: Slot) -> bool:
        """The tokens of this minute were used up. Returns whether nothing else can have counted in it."""
        with self._lock:
            return bool(self._minute and self._minute.refused(slot, self._clock()))


def backoff_delay(attempt: int, *, base: float = 4.0, cap: float = 120.0,
                  server_hint: float | None = None, rng: random.Random | None = None) -> float:
    """Exponential backoff with full jitter, never shorter than the server asked for."""
    rng = rng or random.Random()
    ceiling = min(cap, base * (2 ** attempt))
    delay = rng.uniform(base / 2, ceiling)
    if server_hint is not None:
        delay = max(delay, server_hint + rng.uniform(0.5, 2.0))
    return delay
