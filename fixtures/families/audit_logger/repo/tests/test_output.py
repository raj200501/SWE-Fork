import io
import unittest
from datetime import datetime

from auditlog.alerts import alert_for
from auditlog.console import ConsoleSink
from auditlog.event import new_event
from auditlog.levels import LevelFilter
from auditlog.settings import Settings

NOON = datetime(2026, 2, 11, 12, 0)


class OutputTest(unittest.TestCase):
    def setUp(self):
        self.stream = io.StringIO()

    def test_console_line(self):
        console = ConsoleSink(self.stream, Settings("booking"))
        console.write(new_event(NOON, "info", "seats.held", user="ivo", seats=["A1", "A2"]))
        self.assertEqual(self.stream.getvalue(), '12:00:00 INFO seats.held user=ivo seats=["A1", "A2"]\n')

    def test_trace_only_in_debug_mode(self):
        for debug in (False, True):
            ConsoleSink(self.stream, Settings("booking", debug)).write(new_event(NOON, "trace", "tick"))
        self.assertEqual(self.stream.getvalue(), "12:00:00 TRACE tick\n")

    def test_filter(self):
        console = LevelFilter(ConsoleSink(self.stream, Settings("booking")), "warning")
        console.write(new_event(NOON, "info", "seats.held"))
        console.write(new_event(NOON, "critical", "projector.off"))
        self.assertEqual(self.stream.getvalue(), "12:00:00 CRITICAL projector.off\n")

    def test_alert(self):
        settings = Settings("projection")
        self.assertIsNone(alert_for(settings, new_event(NOON, "error", "lamp.old")))
        self.assertEqual(alert_for(settings, new_event(NOON, "critical", "projector.off", hall=1)),
                         {"title": "projection: projector.off", "since": "12:00", "fields": {"hall": 1}})


if __name__ == "__main__":
    unittest.main()
