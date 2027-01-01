import unittest
from datetime import datetime

from notify.notices import Notice, UnknownTopic
from notify.outbox import Delivery, Outbox
from notify.people import Person
from notify.push import send_push

AT = datetime(2026, 3, 9, 10, 0)


class PushTest(unittest.TestCase):
    def setUp(self):
        self.outbox = Outbox()
        self.notice = Notice("rent", "New bank account", "Please change your standing order.", "warning")

    def test_goes_to_all_devices(self):
        person = Person("ada", "Ada Brook", devices=["a1", "a2"])
        self.assertEqual(send_push(self.outbox, person, self.notice, AT), 2)
        content = {"title": "New bank account", "text": "Please change your standing order.", "sound": "bell"}
        self.assertEqual(self.outbox.sent, [Delivery("push", ("a1", "a2"), content, AT)])

    def test_somebody_without_the_app(self):
        self.assertEqual(send_push(self.outbox, Person("ada", "Ada Brook"), self.notice, AT), 0)
        self.assertEqual(self.outbox.sent, [])

    def test_unknown_topic(self):
        with self.assertRaises(UnknownTopic):
            Notice("weather", "Rain", "Take an umbrella.")


if __name__ == "__main__":
    unittest.main()
