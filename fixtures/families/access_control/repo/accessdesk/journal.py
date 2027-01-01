"""What people have done, oldest entry first."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    login: str
    action: str  # "download" or "remove"
    number: int


class Journal:
    def __init__(self) -> None:
        self.entries: list[Entry] = []

    def add(self, login: str, action: str, number: int) -> None:
        self.entries.append(Entry(login, action, number))
