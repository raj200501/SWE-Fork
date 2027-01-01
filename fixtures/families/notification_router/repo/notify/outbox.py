"""Everything that leaves the house."""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Delivery:
    """One job for a provider: the same content for one or more addresses."""

    channel: str  # For example "push".
    to: tuple[str, ...]  # Addresses in that channel, for example devices.
    content: dict
    at: datetime

    def __post_init__(self) -> None:
        if not self.to:
            raise ValueError("a delivery needs at least one address")


class Outbox:
    def __init__(self) -> None:
        self.sent: list[Delivery] = []  # Oldest first.

    def put(self, delivery: Delivery) -> None:
        self.sent.append(delivery)
