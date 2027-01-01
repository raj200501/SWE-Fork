"""One object that holds everything, and how to load it from a file."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from accessdesk.documents import Document, Documents
from accessdesk.journal import Journal
from accessdesk.people import People, Person
from accessdesk.roles import Roles


@dataclass
class Desk:
    people: People = field(default_factory=People)
    roles: Roles = field(default_factory=Roles)
    documents: Documents = field(default_factory=Documents)
    journal: Journal = field(default_factory=Journal)


def load_desk(path: str | Path) -> Desk:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    desk = Desk()
    for row in data["roles"]:
        desk.roles.define(row["name"], row["actions"], row.get("includes", []))
    for row in data["people"]:
        desk.people.add(Person(**row))
    for row in data["documents"]:
        desk.documents.add(Document(**row | {"added": date.fromisoformat(row["added"]),
                                             "shared_with": set(row.get("shared_with", []))}))
    return desk
