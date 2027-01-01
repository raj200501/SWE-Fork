"""How much a tenant uses our API, hour by hour."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from gatekeeper.clock import HOUR, period_start
from gatekeeper.request import Request


@dataclass(frozen=True)
class HourUsage:
    start: int     # Unix time of the full hour.
    requests: int
    received: int  # Bytes that the tenant sent us.


def hourly_usage(requests: Iterable[Request], tenant: str) -> list[HourUsage]:
    """One entry per hour from the tenant's first request to its last one, quiet hours included."""
    by_hour: dict[int, list[Request]] = {}
    for request in requests:
        if request.tenant == tenant:
            by_hour.setdefault(period_start(request.at, HOUR), []).append(request)
    if not by_hour:
        return []
    report = []
    for start in range(min(by_hour), max(by_hour) + HOUR, HOUR):
        found = by_hour.get(start, [])
        report.append(HourUsage(start, len(found), sum(request.size for request in found)))
    return report
