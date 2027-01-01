"""Signed requests that are repeated until they are accepted."""
from __future__ import annotations

import hashlib
import hmac
from typing import Any

from hookline.endpoints import Endpoint
from hookline.payload import to_json
from hookline.transport import Transport, accepted

DELAYS = (15, 60, 300)  # Seconds before the second, the third and the fourth try.


def try_to_send(transport: Transport, endpoint: Endpoint, message: dict[str, Any]) -> list[int]:
    """Send a JSON message until the endpoint accepts it. Returns the status of every try."""
    body = to_json(message)
    digest = hmac.new(endpoint.secret.encode(), body, hashlib.sha256).hexdigest()
    headers = {"Content-Type": "application/json", "X-Hookline-Signature": f"sha256={digest}"}
    answers = [transport.post(endpoint.url, headers, body)]
    for delay in DELAYS:
        if accepted(answers[-1]):
            break
        transport.pause(delay)
        answers.append(transport.post(endpoint.url, headers, body))
    return answers


def send(transport: Transport, endpoint: Endpoint, message: dict[str, Any]) -> bool:
    """Send a JSON message and return whether the endpoint accepted it in the end."""
    return accepted(try_to_send(transport, endpoint, message)[-1])
