"""Many events in one request."""
from __future__ import annotations

from hookline.deadletters import DeadLetters
from hookline.endpoints import Endpoint
from hookline.events import Event
from hookline.payload import to_lines
from hookline.transport import Transport, accepted

LIMIT = 50  # Events in one request.


def send_batch(transport: Transport, endpoint: Endpoint, events: list[Event],
               dead_letters: DeadLetters | None = None) -> int:
    """Send events together and return how many the endpoint accepted. The others become dead letters."""
    count = 0
    for start in range(0, len(events), LIMIT):
        group = events[start : start + LIMIT]
        rows = [{"id": event.id, "type": event.type, "data": event.data} for event in group]
        status = transport.post(endpoint.url, {"Content-Type": "application/x-ndjson"}, to_lines(rows))
        if accepted(status):
            count += len(group)
        elif dead_letters is not None:
            for event in group:
                dead_letters.add(endpoint.id, event, [status])
    return count
