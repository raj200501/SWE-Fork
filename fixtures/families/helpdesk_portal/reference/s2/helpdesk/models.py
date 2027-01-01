"""Plain data classes used everywhere."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Customer:
    id: str
    name: str
    managed: bool = False  # Has a personal contact in our team.


@dataclass(frozen=True)
class Message:
    author: str
    body: str
    sent: datetime
    kind: str = "reply"  # "reply", or "note" for something staff wrote down for staff.


@dataclass
class Ticket:
    id: int
    customer_id: str
    subject: str
    status: str = "open"  # "open" or "solved"
    messages: list[Message] = field(default_factory=list)

    @property
    def last_activity(self) -> datetime:
        return max((message.sent for message in self.messages), default=datetime.min)

    @property
    def public_messages(self) -> list[Message]:
        """What the customer may see: everything except notes, oldest first."""
        return sorted((m for m in self.messages if m.kind != "note"), key=lambda m: m.sent)
