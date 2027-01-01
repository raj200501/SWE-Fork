import unittest
from datetime import date
from pathlib import Path

from changelog.model import Advisory, BadEntry
from changelog.parser import load_changes, parse_changes

CHANGES = Path(__file__).parent.parent / "data" / "changes.txt"


class ParserTest(unittest.TestCase):
    def test_our_file(self):
        latest = load_changes(CHANGES)[0]
        self.assertEqual((latest.version, latest.released, len(latest.entries)), ("1.9", date(2026, 4, 7), 6))
        self.assertEqual(latest.entries[1].author, "Jonas")
        self.assertEqual(latest.entries[3].advisory, Advisory("ADV-2026-02", date(2026, 4, 21)))

    def test_unknown_kind(self):
        with self.assertRaisesRegex(BadEntry, "WIK-7"):
            parse_changes("== 0.3 2025-01-20 ==\nidea | public | WIK-7 | Editor | Mira | Pages can sing")


if __name__ == "__main__":
    unittest.main()
