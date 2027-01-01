"""Emails that tell teachers in the evening what they have on the next day."""
from __future__ import annotations

from datetime import UTC, datetime, time, timedelta

from slots.models import Booking
from slots.schedule import Schedule
from slots.zones import local, zone_of

EVENING = time(18)


def due_reminders(schedule: Schedule, start: datetime, end: datetime,
                  teacher_id: str | None = None) -> list[tuple[datetime, Booking]]:
    """Everything that has to go out from ``start`` on and before ``end``, sorted by time and teacher.

    For a day off, the time is the one on the clock where the teacher lives.
    """
    teachers = schedule.teachers() if teacher_id is None else [schedule.teacher(teacher_id)]
    found = []
    for teacher in sorted(teachers, key=lambda teacher: teacher.name):
        for booking in schedule.bookings(teacher.id):
            day_before = local(booking.start, teacher.place).date() - timedelta(days=1)
            send_at = datetime.combine(day_before, EVENING, zone_of(teacher.place))
            if start <= send_at < end:
                found.append((send_at if booking.day_off else send_at.astimezone(UTC), booking))
    return sorted(found, key=lambda reminder: reminder[0])
