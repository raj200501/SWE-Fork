"""A request to our API, reduced to what the limits need to know."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    tenant: str       # Short name of the account, such as "lakeside".
    route: str        # Path without parameters, such as "/export".
    at: int           # Unix time in seconds.
    client: str = ""  # Registered name of the program that sent it.
    user: str = ""    # User name, only for "/login".
    size: int = 0     # Length of the body in bytes.

    @property
    def is_health_check(self) -> bool:
        """Health checks are never limited."""
        return self.client == "health-checker"
