"""Tells an endpoint what happened to a parcel."""
from __future__ import annotations

from hookline.endpoints import Endpoint
from hookline.events import Event
from hookline.payload import to_json
from hookline.transport import Transport, accepted


def send_event(transport: Transport, endpoint: Endpoint, event: Event) -> bool:
    """Send one event and return whether the endpoint accepted it."""
    body = to_json({"id": event.id, "type": event.type, "data": event.data})
    return accepted(transport.post(endpoint.url, {"Content-Type": "application/json"}, body))
