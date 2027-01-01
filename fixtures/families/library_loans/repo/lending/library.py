"""The library: all books, members and loans in one place."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date

from lending.errors import BookIsOut, UnknownId
from lending.models import Book, Loan, Member
from lending.opening import Opening
from lending.waitlist import Request, Waitlist


@dataclass
class Library:
    opening: Opening
    books: dict[str, Book] = field(default_factory=dict)
    members: dict[str, Member] = field(default_factory=dict)
    loans: dict[str, Loan] = field(default_factory=dict)  # By the id of the book.
    waitlist: Waitlist = field(default_factory=Waitlist)

    def book(self, book_id: str) -> Book:
        if book_id not in self.books:
            raise UnknownId(f"there is no book {book_id}")
        return self.books[book_id]

    def member(self, member_id: str) -> Member:
        if member_id not in self.members:
            raise UnknownId(f"there is no member {member_id}")
        return self.members[member_id]

    def record(self, loan: Loan) -> None:
        """Add a loan. The book and the member must exist, and the book must not be out."""
        book, member = self.book(loan.book_id), self.member(loan.member_id)
        if book.id in self.loans:
            raise BookIsOut(f"{member.name} cannot have {book.title}, it is out")
        self.loans[book.id] = loan


def read_library(path: str) -> Library:
    """Read a file such as data/sample.json. Days are written like 2026-03-11."""
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    day = date.fromisoformat
    breaks = tuple((day(first), day(last)) for first, last in data["opening"]["breaks"])
    library = Library(Opening(frozenset(data["opening"]["closed_weekdays"]), breaks))
    library.books = {row["id"]: Book(**row) for row in data["books"]}
    library.members = {row["id"]: Member(**row) for row in data["members"]}
    for row in data["loans"]:
        library.record(Loan(row["book"], row["member"], day(row["lent"]), day(row["due"])))
    for row in data["requests"]:
        last = day(row["needed_by"]) if "needed_by" in row else None
        library.waitlist.add(row["book"], Request(row["member"], day(row["made"]), last))
    return library
