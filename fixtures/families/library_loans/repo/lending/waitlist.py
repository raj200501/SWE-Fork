"""Who is waiting for which book. First come, first served."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from lending.opening import within


@dataclass(frozen=True)
class Request:
    member_id: str
    made: date
    needed_by: date | None = None  # The last day on which the member still wants the book.


class Waitlist:
    def __init__(self) -> None:
        self._lines: dict[str, list[Request]] = {}

    def add(self, book_id: str, request: Request) -> None:
        """Put a request at the end of the line for the book."""
        self._lines.setdefault(book_id, []).append(request)

    def take_next(self, book_id: str, day: date) -> str | None:
        """Take the next member out of the line, or None if nobody is left. Drops requests that are over."""
        line = self._lines.get(book_id, [])
        for request in line:
            line.remove(request)
            if within(day, request.made, request.needed_by):
                return request.member_id
        return None
