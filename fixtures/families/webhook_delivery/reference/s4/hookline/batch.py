"""Many events in one request."""
from __future__ import annotations

from hookline.deadletters import DeadLetters
from hookline.delivery import message
from hookline.endpoints import Endpoint
from hookline.events import Event
from hookline.payload import to_lines
from hookline.sending import try_to_send
from hookline.transport import Transport, accepted

LIMIT = 50  # Events in one request.


def send_batch(transport: Transport, endpoint: Endpoint, events: list[Event],
               dead_letters: DeadLetters | None = None) -> int:
    """Send events together and return how many the endpoint accepted. The others become dead letters."""
    count = 0
    for start in range(0, len(events), LIMIT):
        group = events[start : start + LIMIT]
        answers = try_to_send(transport, endpoint, "application/x-ndjson", to_lines(map(message, group)))
        if accepted(answers[-1]):
            count += len(group)
        elif dead_letters is not None:
            for event in group:
                dead_letters.add(endpoint.id, event, answers)
    return count
