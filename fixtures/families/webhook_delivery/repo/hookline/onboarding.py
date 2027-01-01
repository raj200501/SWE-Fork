"""Adds new endpoints."""
from __future__ import annotations

from hookline.endpoints import Endpoint, Registry
from hookline.payload import to_json
from hookline.transport import Transport, accepted


class NotAccepted(Exception):
    """The new endpoint did not accept our greeting."""


def register(transport: Transport, registry: Registry, endpoint: Endpoint) -> None:
    """Greet a new endpoint, and add it to the registry if it accepts the greeting.

    If it does not, `NotAccepted` is raised and the registry stays as it was.
    """
    greeting = to_json({"type": "hello", "endpoint": endpoint.id})
    if not accepted(transport.post(endpoint.url, {"Content-Type": "application/json"}, greeting)):
        raise NotAccepted(endpoint.id)
    registry.save(endpoint)
