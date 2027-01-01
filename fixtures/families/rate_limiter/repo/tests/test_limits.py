import unittest

from gatekeeper.limits import Limit, parse_limit
from gatekeeper.login import LoginGuard
from gatekeeper.overall import OverallThrottle
from gatekeeper.request import Request
from gatekeeper.slots import Slots

NINE = 1776157200


def orders(second):
    return Request("lakeside", "/orders", NINE + second)


class LimitsTest(unittest.TestCase):
    def test_parse_limit(self):
        self.assertEqual(parse_limit("100/minute"), Limit(100, 60))
        with self.assertRaises(ValueError):
            parse_limit("many")

    def test_throttle_refuses_when_the_limit_is_reached(self):
        throttle = OverallThrottle(Limit(2, 60))
        self.assertEqual([throttle.check(orders(n)).allowed for n in (0, 1, 2)], [True, True, False])

    def test_throttle_starts_over(self):
        throttle = OverallThrottle(Limit(1, 60))
        self.assertEqual([throttle.check(orders(n)).allowed for n in (0, 150)], [True, True])

    def test_login_is_locked_after_wrong_passwords(self):
        guard = LoginGuard(Limit(2, 600))
        login = Request("lakeside", "/login", NINE, user="nora")
        guard.failed(login)
        self.assertFalse(guard.is_locked(login))
        guard.failed(login)
        self.assertTrue(guard.is_locked(login))

    def test_a_finished_request_frees_its_slot(self):
        slots = Slots(1)
        self.assertTrue(slots.start(orders(0)))
        self.assertFalse(slots.start(orders(1)))
        slots.finish(orders(0))
        self.assertTrue(slots.start(orders(2)))


if __name__ == "__main__":
    unittest.main()
