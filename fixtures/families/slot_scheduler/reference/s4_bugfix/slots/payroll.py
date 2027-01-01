"""Hours for the payroll. Lessons outside the working hours are paid better."""
from __future__ import annotations

from datetime import datetime, timedelta

from slots.durations import as_hours
from slots.schedule import Schedule
from slots.zones import local


def month_hours(schedule: Schedule, teacher_id: str, year: int, month: int) -> dict[str, str]:
    """How long somebody taught in a month: ``total``, and the part ``outside`` the working hours.

    A lesson belongs to the month in which it starts, where the teacher lives.
    """
    teacher = schedule.teacher(teacher_id)
    total = outside = timedelta()
    for booking in schedule.bookings(teacher_id):
        start, end = local(booking.start, teacher.place), local(booking.end, teacher.place)
        if booking.day_off or (start.year, start.month) != (year, month):
            continue
        opens = datetime.combine(start, teacher.works_from, start.tzinfo)
        closes = datetime.combine(start, teacher.works_to, start.tzinfo)
        # Negative if the lesson is completely before or after work, so at least zero.
        inside = max(min(end, closes) - max(start, opens), timedelta())
        total += end - start
        outside += (end - start) - inside
    return {"total": as_hours(total), "outside": as_hours(outside)}
