"""Tells all endpoints something, such as planned maintenance."""
from __future__ import annotations

from hookline.endpoints import Registry
from hookline.sending import send
from hookline.transport import Transport


def announce(transport: Transport, registry: Registry, text: str) -> list[str]:
    """Send a notice to every endpoint and return the ids of those that did not accept it.

    There is a pause of one second between two endpoints, because some customers have several of
    them on the same server.
    """
    missed = []
    for position, endpoint in enumerate(registry):
        if position > 0:
            transport.pause(1)
        if not send(transport, endpoint, {"type": "notice", "text": text}):
            missed.append(endpoint.id)
    return missed
