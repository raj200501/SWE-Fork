import unittest
from datetime import timedelta
from pathlib import Path

from slots.agenda import agenda
from slots.durations import as_hours
from slots.files import load_schedule
from slots.payroll import month_hours

SAMPLE = Path(__file__).parent.parent / "data" / "school.json"


class ReportsTest(unittest.TestCase):
    def setUp(self):
        self.schedule = load_schedule(str(SAMPLE))

    def test_agenda(self):
        self.assertEqual(agenda(self.schedule, "kofi"),
                         "Kofi Mensah\n"
                         "2026-05-05 10:00-11:30 Drums with Ella\n"
                         "2026-05-06 16:30-17:30 Drums with Theo")

    def test_half_an_hour_after_work(self):
        self.assertEqual(month_hours(self.schedule, "kofi", 2026, 5), {"total": "2:30", "outside": "0:30"})

    def test_length_as_text(self):
        self.assertEqual(as_hours(timedelta(minutes=605)), "10:05")


if __name__ == "__main__":
    unittest.main()
