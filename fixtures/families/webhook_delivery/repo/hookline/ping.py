"""Finds out whether an endpoint works."""
from __future__ import annotations

from hookline.endpoints import Endpoint
from hookline.payload import to_json
from hookline.transport import Transport, accepted


def ping(transport: Transport, endpoint: Endpoint) -> bool:
    """Send a tiny request and return whether the endpoint accepted it."""
    return accepted(transport.post(endpoint.url, {"Content-Type": "application/json"}, to_json({"type": "ping"})))
