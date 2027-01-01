import unittest
from datetime import date

from lending.opening import Opening


class OpeningTest(unittest.TestCase):
    def setUp(self):
        self.opening = Opening(frozenset({6, 0}), ((date(2026, 7, 21), date(2026, 8, 8)),))

    def test_weekdays(self):
        self.assertEqual(self.opening.door_sign(date(2026, 3, 11)), "Open this week: Tue, Wed, Thu, Fri, Sat")

    def test_break(self):
        self.assertTrue(self.opening.is_open(date(2026, 7, 18)))
        self.assertFalse(self.opening.is_open(date(2026, 7, 30)))


if __name__ == "__main__":
    unittest.main()
