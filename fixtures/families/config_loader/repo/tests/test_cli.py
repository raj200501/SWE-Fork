import contextlib
import io
import unittest
from pathlib import Path

from settingskit.cli import main

SAMPLE = str(Path(__file__).parent.parent / "data" / "app.conf")


class CliTest(unittest.TestCase):
    def run_command(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([SAMPLE, *args]), 0)
        return out.getvalue().splitlines()

    def test_show(self):
        self.assertEqual(self.run_command("show", "logs"), ["level: info", "path: logs/guests.log", "max_size: 20"])

    def test_plugins(self):
        self.assertIn("feed (api 2): title, length", self.run_command("plugins"))


if __name__ == "__main__":
    unittest.main()
