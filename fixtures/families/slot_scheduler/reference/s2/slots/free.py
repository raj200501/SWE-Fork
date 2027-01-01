"""When a teacher still has time."""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from slots.schedule import Schedule
from slots.zones import zone_of


def free_slots(schedule: Schedule, teacher_id: str, day: date, minutes: int) -> list[tuple[datetime, datetime]]:
    """The gaps of at least ``minutes`` in the working hours of that day, earliest first."""
    teacher = schedule.teacher(teacher_id)
    zone, needed = zone_of(teacher.place), timedelta(minutes=minutes)
    free_from = datetime.combine(day, teacher.works_from, zone).astimezone(UTC)
    closing = datetime.combine(day, teacher.works_to, zone).astimezone(UTC)
    found = []
    for booking in schedule.bookings(teacher_id):
        if booking.end <= free_from or booking.start >= closing:
            continue
        if booking.start - free_from >= needed:
            found.append((free_from, booking.start))
        free_from = booking.end
    if closing - free_from >= needed:
        found.append((free_from, closing))
    return found
