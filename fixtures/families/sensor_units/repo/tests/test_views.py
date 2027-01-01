import unittest
from datetime import date, datetime
from pathlib import Path

from fieldlog.board import Tile, latest
from fieldlog.chart import chart_line
from fieldlog.log import FieldLog
from fieldlog.week import week_of

SAMPLE = Path(__file__).parent.parent / "data" / "sample.json"
MONDAY = date(2026, 3, 2)


class ViewsTest(unittest.TestCase):
    def setUp(self):
        self.log = FieldLog.from_file(SAMPLE)

    def test_newest_value(self):
        self.assertIn(Tile("mill-gauge", 1.8, "m", datetime(2026, 3, 3, 6)), latest(self.log, "mill"))

    def test_chart(self):
        self.assertEqual(chart_line(self.log, "mill-gauge", MONDAY), {
            "unit": "m", "times": ["06:00", "07:00", "08:00"], "values": [1.2, 1.4, 1.6], "low": 0.5, "high": 2.5})

    def test_week(self):
        week = week_of(self.log, "mill-gauge", MONDAY)
        self.assertEqual(week.days, [1.4, 1.8, None, None, None, None, None])
        self.assertEqual(week.mean, 1.6)


if __name__ == "__main__":
    unittest.main()
