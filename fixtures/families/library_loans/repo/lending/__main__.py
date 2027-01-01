"""The sheet for the morning: python -m lending data/sample.json 2026-03-11"""
from __future__ import annotations

import sys
from datetime import date

from lending.library import read_library
from lending.reminders import due_soon
from lending.shelf import shelf_overview


def main(path: str, day: str) -> None:
    library, today = read_library(path), date.fromisoformat(day)
    print(library.opening.door_sign(today))
    for row in shelf_overview(library, today):
        print(f"{row.title}: " + (f"due {row.due}, days left: {row.days_left}" if row.due else "on the shelf"))
    for member_id, titles in due_soon(library, today).items():
        member = library.member(member_id)
        who = f"the parents of {member.name}" if member.junior else member.name
        print(f"Remind {who} of {', '.join(titles)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
