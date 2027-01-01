import unittest
from datetime import date

from billing.book import Book
from billing.charges import charge_once
from billing.customers import Customer
from billing.money import euros
from billing.plans import Plan
from billing.quotes import first_month
from billing.summary import month_summary


class AmountsTest(unittest.TestCase):
    def setUp(self):
        self.book = Book([Customer("a", "Agency"), Customer("s", "School", tax_exempt=True)])

    def test_charge(self):
        receipt = charge_once(self.book, "a", "New logo", 2000, date(2026, 4, 1))
        self.assertEqual((receipt.number, receipt.tax, receipt.total, receipt.due), (1, 500, 2500, date(2026, 4, 15)))
        self.assertEqual(charge_once(self.book, "s", "New logo", 2000, date(2026, 4, 1)).tax, 0)

    def test_summary_looks_at_one_month(self):
        charge_once(self.book, "a", "New logo", 2000, date(2026, 4, 30))
        charge_once(self.book, "a", "New font", 400, date(2026, 5, 1))
        self.assertEqual(month_summary(self.book, 2026, 5), {"receipts": 1, "net": 400, "tax": 100, "total": 500})

    def test_quote(self):
        plan = Plan("p", "Plus", 1000, 33, setup_fee=3000)
        self.assertEqual(first_month(self.book.customer("a"), plan, 2).total, 6250)
        self.assertEqual(len(first_month(self.book.customer("a"), plan, 10).lines), 1)

    def test_euros(self):
        self.assertEqual([euros(123456), euros(-5)], ["1,234.56 EUR", "-0.05 EUR"])


if __name__ == "__main__":
    unittest.main()
