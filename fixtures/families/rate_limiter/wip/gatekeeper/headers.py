"""Response headers that tell a client where it stands."""
from __future__ import annotations

from gatekeeper.limits import Decision, Limit


def response_headers(decision: Decision) -> dict[str, str]:
    headers = {}
    if decision.remaining is not None:
        headers["RateLimit-Remaining"] = str(decision.remaining)
    if not decision.allowed:
        headers["Retry-After"] = str(decision.retry_after)
    return headers


def policy_header(limit: Limit) -> str:
    """The limit itself, such as "100;w=60". TODO: send it along with every response."""
    return f"{limit.count};w={limit.seconds}"
