"""Tells an endpoint what happened to a parcel."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from hookline.endpoints import Endpoint
from hookline.events import Event
from hookline.payload import to_json
from hookline.sending import try_to_send
from hookline.transport import Transport, accepted

if TYPE_CHECKING:
    from hookline.deadletters import DeadLetters


def message(event: Event) -> dict[str, Any]:
    """What an endpoint gets to know about an event."""
    return {"id": event.id, "type": event.type, "data": event.data}


def send_event(transport: Transport, endpoint: Endpoint, event: Event,
               dead_letters: DeadLetters | None = None) -> bool:
    """Send one event and return whether the endpoint accepted it. If not, it becomes a dead letter."""
    answers = try_to_send(transport, endpoint, "application/json", to_json(message(event)))
    if accepted(answers[-1]):
        return True
    if dead_letters is not None:
        dead_letters.add(endpoint.id, event, answers)
    return False
