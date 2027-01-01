"""Sends requests. Everything that leaves this package goes through a transport."""
from __future__ import annotations

import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

Server = Callable[[str, dict[str, str], bytes], int]


def accepted(status: int) -> bool:
    return 200 <= status <= 299


@dataclass(frozen=True)
class Sent:
    """One request and the answer to it."""

    at: float  # Seconds since the transport was created.
    url: str
    headers: dict[str, str]
    body: bytes
    status: int  # 0 if nobody answered.


class Transport:
    """Sends requests over the network and keeps a record of them in `sent`."""

    def __init__(self) -> None:
        self.sent: list[Sent] = []
        self._started = time.monotonic()

    def post(self, url: str, headers: dict[str, str], body: bytes) -> int:
        """Send a POST request and return the status of the answer, or 0 if nobody answered."""
        at = self._now()
        status = self._exchange(url, headers, body)
        # Keep the whole address, so that the requests of two endpoints cannot get mixed up.
        self.sent.append(Sent(at, url, dict(headers), body, status))
        return status

    def pause(self, seconds: float) -> None:
        """Do nothing for some time."""
        time.sleep(seconds)

    def _now(self) -> float:
        return time.monotonic() - self._started

    def _exchange(self, url: str, headers: dict[str, str], body: bytes) -> int:
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status
        except urllib.error.HTTPError as error:
            return error.code
        except OSError:
            return 0


class FakeTransport(Transport):
    """For tests and for trying things out. Nothing leaves the computer.

    `server(url, headers, body)` plays the other side and returns a status. Without one, every
    status is 200. A pause takes no real time, but it counts in `at`.
    """

    def __init__(self, server: Server | None = None) -> None:
        super().__init__()
        self._server = server or (lambda url, headers, body: 200)
        self._clock = 0.0

    def pause(self, seconds: float) -> None:
        self._clock += seconds

    def _now(self) -> float:
        return self._clock

    def _exchange(self, url: str, headers: dict[str, str], body: bytes) -> int:
        return self._server(url, headers, body)
