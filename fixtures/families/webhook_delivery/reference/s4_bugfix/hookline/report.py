"""Numbers for the weekly meeting."""
from __future__ import annotations

from hookline.endpoints import Endpoint, Registry
from hookline.transport import Sent, accepted


def success_rate(sent: list[Sent], endpoint: Endpoint) -> float | None:
    """Share of the requests to this endpoint that it accepted, or None if there were none."""
    address = endpoint.url.partition("?")[0]  # The record has no query strings.
    answers = [entry.status for entry in sent if entry.url == address]
    if not answers:
        return None
    return sum(map(accepted, answers)) / len(answers)


def troubled(sent: list[Sent], registry: Registry, below: float = 0.9) -> list[str]:
    """Ids of the live endpoints with a success rate under the limit, the lowest rate first."""
    rates = {endpoint.id: success_rate(sent, endpoint) for endpoint in registry if endpoint.mode == "live"}
    low = [name for name, rate in rates.items() if rate is not None and rate < below]
    return sorted(low, key=lambda name: rates[name])
