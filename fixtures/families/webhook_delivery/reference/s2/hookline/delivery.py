"""Tells an endpoint what happened to a parcel."""
from __future__ import annotations

from hookline.endpoints import Endpoint
from hookline.events import Event
from hookline.sending import send
from hookline.transport import Transport


def send_event(transport: Transport, endpoint: Endpoint, event: Event) -> bool:
    """Send one event and return whether the endpoint accepted it."""
    return send(transport, endpoint, {"id": event.id, "type": event.type, "data": event.data})
