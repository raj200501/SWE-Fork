"""Emails that tell teachers in the evening what they have on the next day."""
from __future__ import annotations

from datetime import UTC, datetime, time, timedelta

from slots.models import Booking
from slots.schedule import Schedule
from slots.zones import local, zone_of

EVENING = time(18)


def due_reminders(schedule: Schedule, start: datetime, end: datetime,
                  teacher_id: str | None = None) -> list[tuple[datetime, Booking]]:
    """Everything that has to go out from ``start`` on and before ``end``, one teacher after the other."""
    found = []
    for teacher in schedule.teachers():
        if teacher_id not in (None, teacher.id):
            continue
        for booking in schedule.bookings(teacher.id):
            day_before = local(booking.start, teacher.place).date() - timedelta(days=1)
            send_at = datetime.combine(day_before, EVENING, zone_of(teacher.place)).astimezone(UTC)
            if start <= send_at < end:
                found.append((send_at, booking))
    return found
