import unittest
from datetime import date

from flagship.flags import Flag, Wave
from flagship.survey import survey_group
from flagship.switch import is_on
from flagship.users import User
from flagship.waves import release_day

ANA, BO = User("u-1101"), User("u-1102")


def flag(**fields):
    return Flag(name="dark-mode", owner="Ines", created=date(2026, 2, 1), **{"on": True, **fields})


class UsersTest(unittest.TestCase):
    def test_switch(self):
        self.assertTrue(is_on(flag(), ANA))
        self.assertFalse(is_on(flag(on=False), ANA))
        self.assertFalse(is_on(flag(opted_out=frozenset({"u-1102"})), BO))

    def test_one_wave_for_everybody(self):
        self.assertEqual(release_day(flag(waves=(Wave(date(2026, 4, 7), 100),)), BO), date(2026, 4, 7))
        self.assertIsNone(release_day(flag(), BO))

    def test_testers_are_not_asked(self):
        self.assertEqual(survey_group(flag(testers=frozenset({"u-1101"})), [BO, ANA], 100), ["u-1102"])


if __name__ == "__main__":
    unittest.main()
