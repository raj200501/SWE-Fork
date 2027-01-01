import unittest
from datetime import date, datetime
from pathlib import Path

from auditlog.event import load_events, new_event
from auditlog.summary import daily_summary

SAMPLE = Path(__file__).parent.parent / "data" / "events.json"


class EventsTest(unittest.TestCase):
    def test_extra_arguments_go_into_data(self):
        event = new_event(datetime(2026, 2, 11, 9, 30), "info", "hall.opened", hall=3, name="Blue Hall")
        self.assertEqual(event["name"], "hall.opened")
        self.assertEqual(event["data"], {"hall": 3, "name": "Blue Hall"})

    def test_unknown_level(self):
        with self.assertRaises(ValueError):
            new_event(datetime(2026, 2, 11, 9, 30), "urgent", "hall.opened")

    def test_load_sample(self):
        events = load_events(str(SAMPLE))
        self.assertEqual(events[0]["time"], datetime(2026, 3, 2, 21, 47, 30))

    def test_summary_of_one_day(self):
        events = [
            new_event(datetime(2026, 2, 11, 9, 30), "info", "hall.opened"),
            new_event(datetime(2026, 2, 11, 22, 10), "error", "projector.off"),
            new_event(datetime(2026, 2, 12, 9, 30), "info", "hall.opened"),
        ]
        self.assertEqual(daily_summary(events, date(2026, 2, 11)),
                         {"trace": 0, "info": 1, "warning": 0, "error": 1, "critical": 0})


if __name__ == "__main__":
    unittest.main()
