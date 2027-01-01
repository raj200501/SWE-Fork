"""Tells an endpoint what happened to a parcel."""
from __future__ import annotations

from typing import TYPE_CHECKING

from hookline.endpoints import Endpoint
from hookline.events import Event
from hookline.payload import to_json
from hookline.sending import DELAYS
from hookline.transport import Transport, accepted

if TYPE_CHECKING:
    from hookline.deadletters import DeadLetters


def send_event(transport: Transport, endpoint: Endpoint, event: Event,
               dead_letters: DeadLetters | None = None) -> bool:
    """Send one event and return whether the endpoint accepted it. If not, it becomes a dead letter."""
    headers = {"Content-Type": "application/json"}
    body = to_json({"id": event.id, "type": event.type, "data": event.data})
    answers = [transport.post(endpoint.url, headers, body)]
    for delay in DELAYS:
        if accepted(answers[-1]):
            return True
        transport.pause(delay)
        answers.append(transport.post(endpoint.url, headers, body))
    if accepted(answers[-1]):
        return True
    if dead_letters is not None:
        dead_letters.add(endpoint.id, event, answers)
    return False
