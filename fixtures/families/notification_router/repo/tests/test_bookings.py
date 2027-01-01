import unittest
from datetime import datetime

from notify.bookings import Booking, pass_on, remind
from notify.outbox import Outbox
from notify.people import Person


class BookingsTest(unittest.TestCase):
    def setUp(self):
        self.outbox = Outbox()
        self.ada = Person("ada", "Ada Brook", devices=["a1"])
        self.ben = Person("ben", "Ben Sato", devices=["b1"])

    def test_reminds_an_hour_before(self):
        bookings = [Booking("Workshop", datetime(2026, 3, 9, 15, 0), self.ben),
                    Booking("Laundry room", datetime(2026, 3, 9, 11, 30), self.ada)]
        self.assertEqual(remind(self.outbox, bookings, datetime(2026, 3, 9, 11, 0)), ["ada"])
        self.assertEqual([delivery.content["title"] for delivery in self.outbox.sent], ["Laundry room at 11:30"])

    def test_next_in_the_queue(self):
        booking = Booking("Guest flat", datetime(2026, 3, 20, 14, 0), self.ada, queue=[self.ben])
        self.assertEqual(pass_on(self.outbox, booking, datetime(2026, 3, 9, 11, 0)), "ben")
        self.assertIs(booking.person, self.ben)
        self.assertIsNone(pass_on(self.outbox, booking, datetime(2026, 3, 9, 12, 0)))


if __name__ == "__main__":
    unittest.main()
