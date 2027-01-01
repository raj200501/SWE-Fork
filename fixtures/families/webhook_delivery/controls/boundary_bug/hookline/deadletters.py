"""Events that an endpoint did not accept, kept so that they can be sent later."""
from __future__ import annotations

from dataclasses import dataclass

from hookline.delivery import send_event
from hookline.endpoints import Registry
from hookline.events import Event
from hookline.transport import Transport


@dataclass(frozen=True)
class DeadLetter:
    event: Event
    answers: list[int]  # The status of every try.


class DeadLetters:
    def __init__(self) -> None:
        self._by_endpoint: dict[str, list[DeadLetter]] = {}

    def add(self, endpoint_id: str, event: Event, answers: list[int]) -> None:
        self._by_endpoint.setdefault(endpoint_id, []).append(DeadLetter(event, answers))

    def waiting(self, endpoint_id: str) -> list[DeadLetter]:
        """What is waiting for an endpoint, oldest first."""
        return list(self._by_endpoint.get(endpoint_id, []))

    def take_oldest(self, endpoint_id: str) -> DeadLetter:
        return self._by_endpoint[endpoint_id].pop(0)


def redeliver(transport: Transport, registry: Registry, dead_letters: DeadLetters, endpoint_id: str) -> int:
    """Send the waiting events until one is not accepted. Returns how many were accepted."""
    endpoint = registry.get(endpoint_id)
    count = 0
    while dead_letters.waiting(endpoint_id):
        letter = dead_letters.take_oldest(endpoint_id)
        if not send_event(transport, endpoint, letter.event, dead_letters):
            break  # It is in the list again.
        count += 1
    return count
