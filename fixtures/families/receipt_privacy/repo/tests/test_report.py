import unittest
from datetime import date

from receipts.models import Contact, Line, Order
from receipts.report import monthly_report
from receipts.store import OrderStore


class ReportTest(unittest.TestCase):
    def test_counts_what_was_sold(self):
        store = OrderStore()
        store.add(Order("T-1", date(2026, 1, 9), Contact("Noor Said"), [Line("Teapot", 2, 2400)]))
        store.add(Order("T-2", date(2026, 1, 31), Contact("Jo Park"), [Line("Ladle", 1, 600)], "cancelled"))
        report = monthly_report(store, 2026, 1)
        self.assertEqual((report.orders, report.revenue, report.tax), (1, 4800, 800))
        self.assertEqual([contact.name for contact in report.to_thank], ["Noor Said"])


if __name__ == "__main__":
    unittest.main()
