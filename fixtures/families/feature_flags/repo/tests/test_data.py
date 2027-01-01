import unittest
from pathlib import Path

from flagship.flags import parse_flags
from flagship.overview import overview
from flagship.users import parse_users

DATA = Path(__file__).parent.parent / "data"


class DataTest(unittest.TestCase):
    def test_flags(self):
        flags = parse_flags((DATA / "flags.toml").read_text(encoding="utf-8"))
        self.assertEqual([wave.percent for wave in flags["new-editor"].waves], [10, 40, 50])
        self.assertIn("gift-cards: off (Tarek)", overview(flags))

    def test_users(self):
        users = parse_users((DATA / "users.csv").read_text(encoding="utf-8"))
        self.assertEqual(users[0].attributes, {"plan": "free", "country": "PT"})


if __name__ == "__main__":
    unittest.main()
