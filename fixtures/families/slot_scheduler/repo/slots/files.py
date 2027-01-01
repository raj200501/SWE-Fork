"""Read a schedule from a JSON file."""
from __future__ import annotations

import json
from datetime import date, datetime, time

from slots.models import Teacher
from slots.schedule import Schedule


def load_schedule(path: str) -> Schedule:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    schedule = Schedule()
    for row in data["teachers"]:
        hours = (time.fromisoformat(text) for text in row["works"])
        schedule.add_teacher(Teacher(row["id"], row["name"], row["place"], *hours))
    for row in data["lessons"]:
        start, end = datetime.fromisoformat(row["start"]), datetime.fromisoformat(row["end"])
        schedule.add(row["teacher"], row["title"], start, end)
    for row in data["days_off"]:
        schedule.add_day_off(row["teacher"], row["title"], date.fromisoformat(row["day"]))
    return schedule
