import unittest
from datetime import datetime, timedelta
from pathlib import Path

from slots.files import load_schedule
from slots.schedule import Clash, UnknownTeacher

SAMPLE = Path(__file__).parent.parent / "data" / "school.json"


def at(text):
    return datetime.fromisoformat(text)


class ScheduleTest(unittest.TestCase):
    def setUp(self):
        self.schedule = load_schedule(str(SAMPLE))

    def test_earliest_booking_comes_first(self):
        self.schedule.add("kofi", "Drums with Ada", at("2026-05-05T09:00+00:00"), at("2026-05-05T09:45+00:00"))
        self.assertEqual([booking.title for booking in self.schedule.bookings("kofi")],
                         ["Drums with Ada", "Drums with Ella", "Drums with Theo", "Family visit"])

    def test_overlap_is_refused(self):
        with self.assertRaises(Clash):
            self.schedule.add("kofi", "Drums with Ada", at("2026-05-05T11:00+00:00"), at("2026-05-05T12:00+00:00"))
        with self.assertRaises(Clash):
            self.schedule.add("kofi", "Drums with Ada", at("2026-05-08T10:00+00:00"), at("2026-05-08T11:00+00:00"))

    def test_moved_booking_stays_as_long_as_it_was(self):
        lesson = self.schedule.bookings("kofi")[0]
        moved = self.schedule.move(lesson.id, at("2026-05-05T10:30+00:00"))
        self.assertEqual(moved.end - moved.start, timedelta(minutes=90))

    def test_unknown_teacher(self):
        with self.assertRaises(UnknownTeacher):
            self.schedule.bookings("nobody")


if __name__ == "__main__":
    unittest.main()
