"""Everything that leaves the house."""
from dataclasses import dataclass
from datetime import datetime

from notify.notices import Notice
from notify.people import Person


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


@dataclass(frozen=True)
class Held:
    """A message that did not go out because of what the person has chosen in the app."""

    person_id: str
    channel: str
    notice: Notice
    reason: str  # "opted_out" or "quiet_hours"


class Outbox:
    def __init__(self) -> None:
        self.sent: list[Delivery] = []  # Oldest first.
        self.held: list[Held] = []

    def put(self, delivery: Delivery) -> None:
        self.sent.append(delivery)

    def hold_back(self, person: Person, channel: str, notice: Notice, at: datetime, wake_up: bool = False) -> bool:
        """Puts the notice on the held list if this person must not get it now. Returns False if it may go out.

        With ``wake_up``, quiet hours are no reason to hold it back.
        """
        if notice.topic in person.preferences.opted_out:
            reason = "opted_out"
        elif person.preferences.is_quiet(at) and not wake_up:
            reason = "quiet_hours"
        else:
            return False
        self.held.append(Held(person.id, channel, notice, reason))
        return True
