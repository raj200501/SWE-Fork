"""What somebody has chosen on the settings page of our app."""
from dataclasses import dataclass, field
from datetime import datetime, time

from notify.notices import topic_name


@dataclass
class Preferences:
    opted_out: set[str] = field(default_factory=set)  # Topics.
    quiet: tuple[time, time] | None = None  # Begin and end of the quiet hours.

    def opt_out(self, topic: str) -> None:
        self.opted_out.add(topic_name(topic))

    def opt_in(self, topic: str) -> None:
        self.opted_out.discard(topic_name(topic))

    def is_quiet(self, at: datetime) -> bool:
        """Is ``at`` in the quiet hours? They include their begin, but not their end.

        They stop at midnight, so that one night does not belong to two days.
        """
        if self.quiet is None:
            return False
        begin, end = self.quiet
        now = at.time()
        if begin <= end:
            return begin <= now < end
        return now >= begin
