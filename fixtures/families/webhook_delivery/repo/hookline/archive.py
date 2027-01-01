"""Copies the record of our requests to our own log server. Runs every night."""
from __future__ import annotations

from hookline.payload import to_lines
from hookline.transport import Sent, Transport, accepted

LOG_SERVER = "https://logs.example.org/hookline"


def archive(transport: Transport, sent: list[Sent]) -> bool:
    """Send one line per request. Returns whether the log server took them."""
    rows = [{"at": entry.at, "url": entry.url, "status": entry.status} for entry in sent]
    return accepted(transport.post(LOG_SERVER, {"Content-Type": "application/x-ndjson"}, to_lines(rows)))
