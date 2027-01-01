"""What a teacher has coming up, as text."""
from __future__ import annotations

from slots.schedule import Schedule
from slots.zones import local


def agenda(schedule: Schedule, teacher_id: str) -> str:
    """The teacher's name, then one line per lesson, earliest first. Days off are left out."""
    teacher = schedule.teacher(teacher_id)
    lines = [teacher.name]
    for booking in schedule.bookings(teacher_id):
        if not booking.day_off:
            start, end = local(booking.start, teacher.place), local(booking.end, teacher.place)
            lines.append(f"{start:%Y-%m-%d %H:%M}-{end:%H:%M} {booking.title}")
    return "\n".join(lines)
