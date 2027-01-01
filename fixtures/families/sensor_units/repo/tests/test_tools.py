import unittest
from datetime import date, datetime

from fieldlog.export import export_csv
from fieldlog.gaps import find_gaps
from fieldlog.log import FieldLog
from fieldlog.models import Reading, Sensor, Site
from fieldlog.units import convert, minutes


class ToolsTest(unittest.TestCase):
    def setUp(self):
        self.log = FieldLog()
        self.log.add_site(Site("bridge", "Old Bridge", {"temperature": "C", "level": "ft"}))
        self.log.add_sensor(Sensor("bridge-gauge", "bridge", "level", "ft", every="1h"))

    def test_gap_around_noon(self):
        for hour in [*range(11), *range(14, 24)]:
            self.log.add_reading(Reading("bridge-gauge", datetime(2026, 3, 2, hour), 3.0))
        self.assertEqual(find_gaps(self.log, "bridge-gauge", date(2026, 3, 2)),
                         [(datetime(2026, 3, 2, 10), datetime(2026, 3, 2, 14))])

    def test_lab_gets_metres(self):
        self.log.add_reading(Reading("bridge-gauge", datetime(2026, 3, 2, 9), 10))
        self.assertEqual(export_csv(self.log, "bridge"),
                         "sensor,time,value,unit\nbridge-gauge,2026-03-02T09:00:00,3.048,m\n")

    def test_units(self):
        self.assertEqual(convert(212, "F", "C"), 100)
        self.assertEqual(minutes("2h"), 120)
        with self.assertRaises(ValueError):
            convert(1, "m", "C")


if __name__ == "__main__":
    unittest.main()
