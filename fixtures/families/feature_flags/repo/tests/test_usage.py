import unittest
from datetime import date

from flagship.cleanup import unused_flags
from flagship.flags import Flag
from flagship.usage import Usage
from flagship.users import User


class UsageTest(unittest.TestCase):
    def setUp(self):
        self.flag = Flag("dark-mode", True, "Ines", date(2026, 2, 1), testers=frozenset({"u-1101"}))
        self.usage = Usage()
        self.usage.record(self.flag, User("u-1102"), date(2026, 3, 30))
        self.usage.record(self.flag, User("u-1101"), date(2026, 5, 4))

    def test_testers_do_not_count(self):
        self.assertEqual(self.usage.count("dark-mode"), 1)
        self.assertEqual(self.usage.last_used("dark-mode"), date(2026, 3, 30))

    def test_unused_flags(self):
        self.assertEqual(unused_flags([self.flag], self.usage, date(2026, 6, 2)), [("dark-mode", 3)])
        self.assertEqual(unused_flags([self.flag], self.usage, date(2026, 5, 29)), [])


if __name__ == "__main__":
    unittest.main()
