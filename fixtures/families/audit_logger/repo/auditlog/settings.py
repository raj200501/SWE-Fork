"""What a service tells us about itself."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    service: str
    debug: bool = False  # Only on our own computers, never where customers are.
