"""What a teacher has coming up, as text."""
from __future__ import annotations

from slots.schedule import Schedule


def agenda(schedule: Schedule, teacher_id: str) -> str:
    """The teacher's name, then one line per lesson, earliest first. Days off are left out."""
    lines = [schedule.teacher(teacher_id).name]
    for booking in schedule.bookings(teacher_id):
        if not booking.day_off:
            lines.append(f"{booking.start:%Y-%m-%d %H:%M}-{booking.end:%H:%M} {booking.title}")
    return "\n".join(lines)
