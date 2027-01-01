import unittest
from datetime import date, datetime

from notify.notices import Notice
from notify.outbox import Outbox
from notify.people import Person
from notify.push import send_push
from notify.screens import show
from notify.summary import daily_summary


class SummaryTest(unittest.TestCase):
    def test_counts_per_channel(self):
        outbox, ada = Outbox(), Person("ada", "Ada Brook", devices=["a1"])
        notice = Notice("events", "Flea market", "On Saturday in the yard.")
        send_push(outbox, ada, notice, datetime(2026, 3, 9, 10, 0))
        show(outbox, "B", [notice], datetime(2026, 3, 9, 10, 5))
        send_push(outbox, ada, notice, datetime(2026, 3, 9, 17, 0))
        send_push(outbox, ada, notice, datetime(2026, 3, 11, 9, 0))
        self.assertEqual(daily_summary(outbox, date(2026, 3, 9)), {"push": 2, "screen": 1})
        self.assertEqual(daily_summary(outbox, date(2026, 3, 10)), {})


if __name__ == "__main__":
    unittest.main()
