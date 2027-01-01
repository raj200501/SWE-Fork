"""Many events in one request."""
from __future__ import annotations

from hookline.delivery import message
from hookline.endpoints import Endpoint
from hookline.events import Event
from hookline.payload import to_lines
from hookline.sending import try_to_send
from hookline.transport import Transport, accepted

LIMIT = 50  # Events in one request.


def send_batch(transport: Transport, endpoint: Endpoint, events: list[Event]) -> int:
    """Send events together and return how many the endpoint accepted."""
    count = 0
    for start in range(0, len(events), LIMIT):
        group = events[start : start + LIMIT]
        answers = try_to_send(transport, endpoint, "application/x-ndjson", to_lines(map(message, group)))
        if accepted(answers[-1]):
            count += len(group)
    return count
