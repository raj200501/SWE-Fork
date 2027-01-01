"""What we want to say."""
from dataclasses import dataclass

TOPICS = ("bookings", "events", "rent", "repairs", "security")
LEVELS = ("info", "warning", "critical")


class UnknownTopic(ValueError):
    """The topic is not one of TOPICS."""


def topic_name(text: str) -> str:
    """The topic in our spelling. Files from the old app have capitals, for example ``Events``."""
    name = text.strip().lower()
    if name not in TOPICS:
        raise UnknownTopic(text)
    return name


@dataclass(frozen=True)
class Notice:
    topic: str
    title: str
    text: str
    level: str = "info"

    def __post_init__(self) -> None:
        if self.topic not in TOPICS:
            raise UnknownTopic(self.topic)
        if self.level not in LEVELS:
            raise ValueError(f"unknown level: {self.level}")
