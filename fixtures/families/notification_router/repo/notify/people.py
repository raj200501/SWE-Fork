"""The residents."""
import json
from dataclasses import dataclass, field
from datetime import time

from notify.preferences import Preferences


@dataclass
class Person:
    id: str
    name: str
    email: str | None = None
    phone: str | None = None
    devices: list[str] = field(default_factory=list)  # Phones and tablets with our app.
    preferences: Preferences = field(default_factory=Preferences)


def load_people(path: str) -> dict[str, Person]:
    """Reads a file like ``data/residents.json`` and returns the people by id."""
    with open(path, encoding="utf-8") as file:
        rows = json.load(file)
    people = {}
    for row in rows:
        preferences = Preferences()
        for topic in row.get("opted_out", []):
            preferences.opt_out(topic)
        if "quiet" in row:
            begin, end = row["quiet"]
            preferences.quiet = (time.fromisoformat(begin), time.fromisoformat(end))
        people[row["id"]] = Person(row["id"], row["name"], row.get("email"), row.get("phone"),
                                   row.get("devices", []), preferences)
    return people
