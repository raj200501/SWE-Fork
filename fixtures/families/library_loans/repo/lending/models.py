"""Books, members and loans."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Book:
    id: str
    title: str
    author: str
    partner: str | None = None  # The partner library that the book belongs to, or None if it is ours.


@dataclass(frozen=True)
class Member:
    id: str
    name: str
    junior: bool = False  # Under 16.


@dataclass
class Loan:
    book_id: str
    member_id: str
    lent: date
    due: date  # The last day on which the book is not late.
