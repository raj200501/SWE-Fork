"""When a teacher still has time."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from slots.schedule import Schedule
from slots.zones import local, zone_of


def _taken(schedule: Schedule, teacher_id: str, day: date, until: date) -> list[tuple[datetime, datetime]]:
    """Everything that is booked in these weeks, moved back to the first one."""
    place = schedule.teacher(teacher_id).place
    taken = []
    for booking in schedule.bookings(teacher_id):
        start, end = local(booking.start, place), local(booking.end, place)
        for week in range((until - day).days // 7 + 1):
            taken.append((start - timedelta(weeks=week), end - timedelta(weeks=week)))
    return sorted(taken)


def free_slots(schedule: Schedule, teacher_id: str, day: date, minutes: int,
               until: date | None = None) -> list[tuple[datetime, datetime]]:
    """The gaps of at least ``minutes`` in the working hours of that day, in every week until ``until``."""
    teacher = schedule.teacher(teacher_id)
    zone, needed = zone_of(teacher.place), timedelta(minutes=minutes)
    free_from = datetime.combine(day, teacher.works_from, zone)
    closing = datetime.combine(day, teacher.works_to, zone)
    found = []
    for start, end in _taken(schedule, teacher_id, day, until or day):
        if end <= free_from or start >= closing:
            continue
        if start - free_from >= needed:
            found.append((free_from, start))
        free_from = end
    if closing - free_from >= needed:
        found.append((free_from, closing))
    return found
