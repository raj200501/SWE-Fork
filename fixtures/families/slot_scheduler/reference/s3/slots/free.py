"""When a teacher still has time."""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from slots.schedule import WEEK, Schedule
from slots.zones import zone_of


def free_slots(schedule: Schedule, teacher_id: str, day: date, minutes: int,
               until: date | None = None) -> list[tuple[datetime, datetime]]:
    """The gaps of at least ``minutes`` in the working hours of that day, earliest first.

    With ``until``, a gap is a time that is also free in every following week up to that date.
    """
    teacher = schedule.teacher(teacher_id)
    zone, needed = zone_of(teacher.place), timedelta(minutes=minutes)
    free_from = datetime.combine(day, teacher.works_from, zone).astimezone(UTC)
    closing = datetime.combine(day, teacher.works_to, zone).astimezone(UTC)
    weeks = range((max(until or day, day) - day).days // 7 + 1)
    # Bookings of later weeks block the same time on the first day.
    taken = sorted((booking.start - week * WEEK, booking.end - week * WEEK)
                   for booking in schedule.bookings(teacher_id) for week in weeks)
    found = []
    for start, end in taken:
        if end <= free_from or start >= closing:
            continue
        if start - free_from >= needed:
            found.append((free_from, start))
        free_from = end
    if closing - free_from >= needed:
        found.append((free_from, closing))
    return found
