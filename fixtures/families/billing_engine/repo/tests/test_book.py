import unittest
from datetime import date
from pathlib import Path

from billing.book import UnknownCustomer, load_book
from billing.records import LineItem

DEMO = str(Path(__file__).parent.parent / "data" / "demo.toml")


class BookTest(unittest.TestCase):
    def setUp(self):
        self.book = load_book(DEMO)

    def test_items_stay_open_until_they_are_closed(self):
        self.book.note("finch", LineItem("Phone call", 700))
        self.assertEqual([item.text for item in self.book.open_items("finch")], ["Phone call"])
        self.book.close_items("finch")
        self.assertEqual(self.book.open_items("finch"), [])

    def test_unknown_customer(self):
        with self.assertRaises(UnknownCustomer):
            self.book.note("nobody", LineItem("Phone call", 700))

    def test_subscription_is_active_from_its_first_day(self):
        library = self.book.subscriptions[3]
        self.assertEqual([library.active_on(date(2025, 12, 31)), library.active_on(date(2026, 1, 1))], [False, True])


if __name__ == "__main__":
    unittest.main()
