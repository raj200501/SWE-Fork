"""Who is booked when. Everything is kept in memory."""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from itertools import count

from slots.models import Booking, Teacher
from slots.zones import local, zone_of

WEEK = timedelta(weeks=1)


class UnknownTeacher(LookupError):
    """There is no teacher with this id."""


class Clash(Exception):
    """The teacher has something else at that time."""


class Schedule:
    def __init__(self) -> None:
        self._teachers: dict[str, Teacher] = {}
        self._bookings: dict[int, Booking] = {}
        self._ids = count(1)

    def add_teacher(self, teacher: Teacher) -> None:
        self._teachers[teacher.id] = teacher

    def teacher(self, teacher_id: str) -> Teacher:
        if teacher_id not in self._teachers:
            raise UnknownTeacher(teacher_id)
        return self._teachers[teacher_id]

    def teachers(self) -> list[Teacher]:
        return list(self._teachers.values())

    def bookings(self, teacher_id: str) -> list[Booking]:
        """Lessons and days off of one teacher, earliest first."""
        self.teacher(teacher_id)
        own = [booking for booking in self._bookings.values() if booking.teacher_id == teacher_id]
        return sorted(own, key=lambda booking: booking.start)

    def add(self, teacher_id: str, title: str, start: datetime, end: datetime, day_off: bool = False) -> Booking:
        """Book a teacher. Back to back is fine, but an overlap raises Clash."""
        start, end = start.astimezone(UTC), end.astimezone(UTC)
        self._refuse_clash(teacher_id, start, end)
        booking = Booking(next(self._ids), teacher_id, title, start, end, day_off)
        self._bookings[booking.id] = booking
        return booking

    def add_weekly(self, teacher_id: str, title: str, start: datetime, end: datetime, until: date) -> list[Booking]:
        """Book the same time every week, as long as a lesson starts on ``until`` or earlier where the teacher lives.

        If one of the lessons clashes, none of them is booked.
        """
        first_day = local(start, self.teacher(teacher_id).place).date()
        weeks = range((until - first_day).days // 7 + 1)
        lessons = [(start + week * WEEK, end + week * WEEK) for week in weeks]
        for lesson in lessons:
            self._refuse_clash(teacher_id, *lesson)
        return [self.add(teacher_id, title, *lesson) for lesson in lessons]

    def add_day_off(self, teacher_id: str, title: str, day: date) -> Booking:
        midnight = datetime.combine(day, time(), zone_of(self.teacher(teacher_id).place))
        return self.add(teacher_id, title, midnight, midnight + timedelta(days=1), day_off=True)

    def move(self, booking_id: int, start: datetime) -> Booking:
        """Give a booking a new start. It stays as long as it was."""
        old, start = self._bookings[booking_id], start.astimezone(UTC)
        moved = replace(old, start=start, end=start + (old.end - old.start))
        self._refuse_clash(old.teacher_id, moved.start, moved.end, moving=booking_id)
        self._bookings[booking_id] = moved
        return moved

    def cancel(self, booking_id: int) -> None:
        del self._bookings[booking_id]

    def _refuse_clash(self, teacher_id: str, start: datetime, end: datetime, moving: int | None = None) -> None:
        for other in self.bookings(teacher_id):
            if other.id != moving and start < other.end and other.start < end:
                raise Clash(other.title)
