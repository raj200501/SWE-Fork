import unittest
from datetime import date

from expenses.bank import Bank, NoRate
from expenses.models import Drive, Receipt, Trip
from expenses.overview import trip_table

MONDAY, TUESDAY = date(2026, 5, 4), date(2026, 5, 5)


class TripTableTest(unittest.TestCase):
    def table(self, receipts, drives=()):
        bank = Bank()
        bank.set_rate("CHF", MONDAY, "1.0500")
        return trip_table(Trip("T-9", "Mika Laine", "Bern", MONDAY, TUESDAY, list(receipts), list(drives)), bank)

    def test_oldest_row_comes_first(self):
        rows = self.table([Receipt("R-91", TUESDAY, "Lake Cafe", 1200, "CHF"),
                           Receipt("R-90", MONDAY, "Parking", 850, "EUR")])
        self.assertEqual(rows, [("2026-05-04", "Parking", "EUR 8.50", "EUR 8.50"),
                                ("2026-05-05", "Lake Cafe", "CHF 12.00", "EUR 12.60")])

    def test_drives_have_no_amount(self):
        self.assertEqual(self.table([], [Drive(MONDAY, 12)]), [("2026-05-04", "Own car, 12 km", "", "")])

    def test_unknown_currency(self):
        with self.assertRaises(NoRate):
            self.table([Receipt("R-92", MONDAY, "Lake Cafe", 1200, "XXX")])


if __name__ == "__main__":
    unittest.main()
