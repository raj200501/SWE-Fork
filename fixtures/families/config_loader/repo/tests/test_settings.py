import unittest
from pathlib import Path

from settingskit.errors import ConfigError
from settingskit.logs import LogSettings, load_logs
from settingskit.parser import parse
from settingskit.server import load_server
from settingskit.startup import startup_line

SAMPLE = Path(__file__).parent.parent / "data" / "app.conf"


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.sections = parse(SAMPLE.read_text(encoding="utf-8"))

    def test_server(self):
        server = load_server(self.sections)
        self.assertEqual((server.host, server.port, server.debug), ("0.0.0.0", 8080, False))
        self.assertEqual(server.allowed_hosts, ["guests.example.com", "localhost"])

    def test_port_out_of_range(self):
        with self.assertRaises(ConfigError):
            load_server({"server": {"port": "70000"}})

    def test_logs(self):
        self.assertEqual(load_logs(self.sections), LogSettings("info", "logs/guests.log", 20))
        self.assertEqual(load_logs({}), LogSettings("info", None, 10))

    def test_startup_line(self):
        self.assertEqual(startup_line(self.sections),
                         "Guest book # 1 is running on http://0.0.0.0:8080 (log level: info)")


if __name__ == "__main__":
    unittest.main()
