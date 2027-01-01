"""Everybody who has a login."""
from __future__ import annotations

from dataclasses import dataclass

from accessdesk.errors import UnknownPerson


@dataclass(frozen=True)
class Person:
    login: str
    name: str
    role: str
    status: str = "active"  # "active", "away" or "suspended". The website shows it next to the name.


class People:
    def __init__(self) -> None:
        self._by_login: dict[str, Person] = {}

    def add(self, person: Person) -> None:
        """Add a person, or replace the one who has the same login."""
        self._by_login[person.login] = person

    def get(self, login: str) -> Person:
        if login not in self._by_login:
            raise UnknownPerson(login)
        return self._by_login[login]

    def everyone(self) -> list[Person]:
        """All people, sorted by name. This is also the contact page of the website."""
        return sorted(self._by_login.values(), key=lambda person: person.name)
