import unittest
from datetime import date

from lending.library import Library
from lending.opening import Opening
from lending.pickup import Slip, pickup_slip
from lending.waitlist import Request


class WaitlistTest(unittest.TestCase):
    def setUp(self):
        self.library = Library(Opening())
        self.library.waitlist.add("b4", Request("m2", date(2026, 3, 3)))
        self.library.waitlist.add("b4", Request("m1", date(2026, 3, 4)))

    def test_slip_for_the_first_in_line(self):
        self.assertEqual(pickup_slip(self.library, "b4", date(2026, 3, 10)), Slip("b4", "m2", date(2026, 3, 13)))

    def test_line_ends(self):
        taken = [self.library.waitlist.take_next("b4", date(2026, 3, 10)) for _ in range(3)]
        self.assertEqual(taken, ["m2", "m1", None])


if __name__ == "__main__":
    unittest.main()
