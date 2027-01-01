import unittest
from datetime import date, datetime

from fieldlog.log import FieldLog, UnknownId
from fieldlog.models import Reading, Sensor, Site


class LogTest(unittest.TestCase):
    def setUp(self):
        self.log = FieldLog()
        self.log.add_site(Site("bridge", "Old Bridge", {"temperature": "C", "level": "m"}))
        self.log.add_sensor(Sensor("bridge-gauge", "bridge", "level", "m"))

    def test_late_readings_go_to_their_place(self):
        for hour in (9, 7, 8):
            self.log.add_reading(Reading("bridge-gauge", datetime(2026, 3, 2, hour), float(hour)))
        self.assertEqual([r.value for r in self.log.readings("bridge-gauge")], [7.0, 8.0, 9.0])

    def test_one_day(self):
        for day in (2, 3):
            self.log.add_reading(Reading("bridge-gauge", datetime(2026, 3, day), float(day)))
        self.assertEqual([r.value for r in self.log.readings("bridge-gauge", date(2026, 3, 3))], [3.0])

    def test_unknown_sensor(self):
        with self.assertRaises(UnknownId):
            self.log.add_reading(Reading("bridge-air", datetime(2026, 3, 2), 1.0))


if __name__ == "__main__":
    unittest.main()
