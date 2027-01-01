"""Signed requests that are repeated until they are accepted."""
from __future__ import annotations

import hashlib
import hmac
from typing import Any

from hookline.endpoints import Endpoint
from hookline.payload import to_json
from hookline.transport import Transport, accepted

DELAYS = (15, 60, 300)  # Seconds before the second, the third and the fourth try.


def try_to_send(transport: Transport, endpoint: Endpoint, content_type: str, body: bytes) -> list[int]:
    """Send a request until the endpoint accepts it. Returns the status of every try."""
    headers = {"Content-Type": content_type}
    if endpoint.mode != "development":  # Developers have a tool that changes the line breaks.
        digest = hmac.new(endpoint.secret.encode(), body, hashlib.sha256).hexdigest()
        headers["X-Hookline-Signature"] = f"sha256={digest}"
    answers = [transport.post(endpoint.url, headers, body)]
    for delay in DELAYS:
        if accepted(answers[-1]):
            break
        transport.pause(delay)
        answers.append(transport.post(endpoint.url, headers, body))
    return answers


def send(transport: Transport, endpoint: Endpoint, message: dict[str, Any]) -> bool:
    """Send a JSON message and return whether the endpoint accepted it in the end."""
    return accepted(try_to_send(transport, endpoint, "application/json", to_json(message))[-1])
