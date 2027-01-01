"""Callers and records."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Caller:
    """Who sends a request."""

    tenant: str
    name: str
    role: str = "member"  # "member" or "admin"


@dataclass(frozen=True)
class Record:
    id: int  # Unique across all tenants.
    tenant: str
    kind: str  # Chosen by the tenant, for example "contract".
    title: str
    body: str = ""
    labels: tuple[str, ...] = ()
    related: tuple[int, ...] = ()  # Ids of other records of the same tenant.
    owner: str = ""
    deleted_at: datetime | None = None
