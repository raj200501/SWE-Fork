"""Finds out whether an endpoint works."""
from __future__ import annotations

from hookline.endpoints import Endpoint
from hookline.sending import send
from hookline.transport import Transport


def ping(transport: Transport, endpoint: Endpoint) -> bool:
    """Send a tiny request and return whether the endpoint accepted it."""
    return send(transport, endpoint, {"type": "ping"})
