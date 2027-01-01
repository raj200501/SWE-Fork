import unittest
from pathlib import Path

from changelog.overview import overview
from changelog.parser import load_changes, parse_changes

CHANGES = Path(__file__).parent.parent / "data" / "changes.txt"


class OverviewTest(unittest.TestCase):
    def test_one_row_per_version(self):
        rows = overview(load_changes(CHANGES))
        self.assertEqual([row.version for row in rows], ["1.9", "1.8", "1.7"])
        self.assertEqual(rows[2].tickets, ["WIK-149 Jonas", "WIK-152 Tove", "WIK-155 Mira"])
        self.assertEqual(rows[2].advisories, ["WIK-152: ADV-2026-01, page online on 2026-02-17"])

    def test_advisory_is_still_missing(self):
        row, = overview(parse_changes("== 0.3 2025-01-20 ==\nsecurity | public | WIK-8 | Editor | Mira | No scripts"))
        self.assertEqual(row.advisories, ["WIK-8: no advisory yet"])


if __name__ == "__main__":
    unittest.main()
