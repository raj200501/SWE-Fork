import unittest
from datetime import date
from pathlib import Path

from lending.errors import BookIsOut, UnknownId
from lending.labels import spine_label
from lending.library import read_library
from lending.models import Loan
from lending.reminders import due_soon
from lending.shelf import shelf_overview

SAMPLE = Path(__file__).parent.parent / "data" / "sample.json"
TODAY = date(2026, 3, 11)


class SampleTest(unittest.TestCase):
    def setUp(self):
        self.library = read_library(str(SAMPLE))

    def test_overview(self):
        rows = shelf_overview(self.library, TODAY)
        self.assertEqual(rows[0], ("Bread and Stone", None, None, None))
        self.assertEqual(rows[1], ("Maps of the Coast", "m1", date(2026, 3, 14), 3))

    def test_due_soon(self):
        self.assertEqual(due_soon(self.library, TODAY), {"m1": ["Small Engines"], "m3": ["Winter Birds"]})

    def test_record_refuses(self):
        with self.assertRaises(BookIsOut):
            self.library.record(Loan("b1", "m2", TODAY, TODAY))
        with self.assertRaises(UnknownId):
            self.library.record(Loan("b4", "m9", TODAY, TODAY))

    def test_label_of_a_partner_book(self):
        self.assertEqual(spine_label(self.library.book("b5")), "SAN m (Norden City Library)")


if __name__ == "__main__":
    unittest.main()
