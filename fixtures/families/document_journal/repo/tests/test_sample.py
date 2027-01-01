import unittest
from pathlib import Path

from draftroom.cleanup import tidy
from draftroom.outline import headings
from draftroom.project import UnknownDocument, load_project
from draftroom.renaming import rename
from draftroom.stats import reading_minutes, word_count
from draftroom.todo import open_points, tick_off

SAMPLE = Path(__file__).parent.parent / "data" / "lake.txt"


class SampleTest(unittest.TestCase):
    def setUp(self):
        self.project = load_project(str(SAMPLE))

    def test_documents(self):
        self.assertEqual([d.id for d in self.project.documents()], ["harbour", "ridge", "packing", "bus"])
        self.assertEqual(self.project.document("packing").title, "What to pack")
        with self.assertRaises(UnknownDocument):
            self.project.document("castle")

    def test_rename_changes_links(self):
        self.assertEqual(rename(self.project, "packing", "Packing list"), ["ridge"])
        self.assertIn("[[Packing list]]", self.project.document("ridge").lines[3])

    def test_tick_off(self):
        self.assertEqual(tick_off(self.project, "bus", 4), "Find out when the last one goes back")
        self.assertEqual([point[:2] for point in open_points(self.project)], [("ridge", 3)])

    def test_sample_is_tidy(self):
        self.assertFalse(tidy(self.project, "ridge"))

    def test_headings(self):
        self.assertEqual(headings(self.project.document("ridge")), ["With children"])

    def test_length(self):
        packing = self.project.document("packing")
        self.assertEqual((word_count(packing), reading_minutes(packing)), (19, 1))


if __name__ == "__main__":
    unittest.main()
