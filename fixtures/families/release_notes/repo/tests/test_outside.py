import unittest
from datetime import date
from pathlib import Path

from changelog.forum import forum_post
from changelog.model import Entry, Release
from changelog.parser import load_changes
from changelog.website import version_page
from changelog.window import whats_new

CHANGES = Path(__file__).parent.parent / "data" / "changes.txt"


class OutsideTest(unittest.TestCase):
    def test_window_shows_the_newest_versions(self):
        latest, before = whats_new(load_changes(CHANGES), versions=2)
        self.assertEqual(latest["version"], "1.9")
        self.assertNotIn("Editor tests no longer fail on Sundays", latest["changes"])
        self.assertEqual(before, {"version": "1.8", "released": "2026-03-12", "changes": [
            "Tables keep the width of their columns", "Results can be limited to one space",
            "Pasted text no longer loses its links"]})

    def test_forum_has_room_for_three_changes(self):
        entries = [Entry("fix", "public", f"WIK-{n}", "Search", "Mira", f"Fix {n}") for n in range(1, 6)]
        self.assertEqual(forum_post(Release("0.3", date(2025, 1, 20), entries)),
                         {"title": "Version 0.3 is out", "changes": ["Fix 1", "Fix 2", "Fix 3"], "more": 2})

    def test_page_starts_with_new_features(self):
        self.assertEqual(version_page(load_changes(CHANGES)[1]), [
            ("feature", "Results can be limited to one space"), ("change", "Tables keep the width of their columns"),
            ("fix", "Pasted text no longer loses its links")])


if __name__ == "__main__":
    unittest.main()
