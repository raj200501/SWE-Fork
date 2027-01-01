"""Adds new endpoints."""
from __future__ import annotations

from hookline.endpoints import Endpoint, Registry
from hookline.sending import send
from hookline.transport import Transport


class NotAccepted(Exception):
    """The new endpoint did not accept our greeting."""


def register(transport: Transport, registry: Registry, endpoint: Endpoint) -> None:
    """Greet a new endpoint, and add it to the registry if it accepts the greeting.

    If it does not, `NotAccepted` is raised and the registry stays as it was.
    """
    if not send(transport, endpoint, {"type": "hello", "endpoint": endpoint.id}):
        raise NotAccepted(endpoint.id)
    registry.save(endpoint)
