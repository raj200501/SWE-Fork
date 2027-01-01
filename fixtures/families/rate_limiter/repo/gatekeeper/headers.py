"""Response headers that tell a client where it stands."""
from __future__ import annotations

from gatekeeper.limits import Decision


def response_headers(decision: Decision) -> dict[str, str]:
    headers = {}
    if decision.remaining is not None:
        headers["RateLimit-Remaining"] = str(decision.remaining)
    if not decision.allowed:
        headers["Retry-After"] = str(decision.retry_after)
    return headers
