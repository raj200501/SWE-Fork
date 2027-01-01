"""Who gets our requests."""
from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path


class UnknownEndpoint(LookupError):
    """Nobody has registered an endpoint with this id."""


@dataclass(frozen=True)
class Endpoint:
    """An address on the server of a customer."""

    id: str
    url: str
    secret: str  # Only we and the customer know it.
    mode: str = "live"  # "live", "staging" or "development"


class Registry:
    """All endpoints, in the order in which they were added."""

    def __init__(self, endpoints: Iterable[Endpoint] = ()) -> None:
        self._by_id = {endpoint.id: endpoint for endpoint in endpoints}

    def __iter__(self) -> Iterator[Endpoint]:
        return iter(list(self._by_id.values()))

    def get(self, endpoint_id: str) -> Endpoint:
        try:
            return self._by_id[endpoint_id]
        except KeyError:
            raise UnknownEndpoint(endpoint_id) from None

    def save(self, endpoint: Endpoint) -> None:
        """Add an endpoint, or replace the one with the same id."""
        self._by_id[endpoint.id] = endpoint


def load_registry(path: str) -> Registry:
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    return Registry(Endpoint(**row) for row in rows)
