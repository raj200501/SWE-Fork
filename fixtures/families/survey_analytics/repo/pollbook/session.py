"""Who is looking at which survey."""
from __future__ import annotations

from dataclasses import dataclass

from pollbook.models import Survey


@dataclass(frozen=True)
class Reader:
    name: str
    role: str = "staff"  # "staff", "lead" (runs a department) or "steward" (keeps our data in order)
    trained: bool = False  # Has passed the yearly course.


@dataclass(frozen=True)
class Session:
    survey: Survey
    reader: Reader
