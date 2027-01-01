import unittest
from datetime import date

from billing.book import Book
from billing.charges import charge_once
from billing.customers import Customer
from billing.overdue import overdue


class OverdueTest(unittest.TestCase):
    def test_longest_wait_comes_first(self):
        book = Book([Customer("a", "Agency")])
        for day in (date(2026, 5, 20), date(2026, 5, 4), date(2026, 5, 1)):
            charge_once(book, "a", "Support", 1000, day)
        book.receipts[2].paid = True
        self.assertEqual(overdue(book, date(2026, 6, 4)), [(2, 17), (1, 1)])


if __name__ == "__main__":
    unittest.main()
