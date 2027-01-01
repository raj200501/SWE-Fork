import unittest
from datetime import date
from pathlib import Path

from expenses.bank import Bank
from expenses.files import load_bank, load_trips
from expenses.models import Receipt, Trip
from expenses.months import costs_by_month
from expenses.repeats import find_repeats
from expenses.signing import to_sign

DATA = Path(__file__).parent.parent / "data"
DAY = date(2026, 5, 4)


def trip(*receipts):
    return Trip("T-9", "Mika Laine", "Graz", DAY, DAY, list(receipts))


class ListsTest(unittest.TestCase):
    def test_sign_from_500_euros(self):
        receipts = [Receipt("R-90", DAY, "Hotel", 49_999, "EUR"), Receipt("R-91", DAY, "Hotel", 50_000, "EUR")]
        self.assertEqual(to_sign([trip(*receipts)], Bank()), ["R-91"])

    def test_costs_of_a_month(self):
        trips = [trip(Receipt("R-90", DAY, "Hotel", 9000, "EUR")), trip(Receipt("R-91", DAY, "Parking", 850, "EUR"))]
        self.assertEqual(costs_by_month(trips, Bank()), {"2026-05": 9850})

    def test_same_receipt_on_two_trips(self):
        first, second = Receipt("R-90", DAY, "Parking", 850, "EUR"), Receipt("R-91", DAY, "Parking", 850, "EUR")
        self.assertEqual(find_repeats([trip(first), trip(second)]), ["R-91"])

    def test_files(self):
        trips, bank = load_trips(str(DATA / "trips.json")), load_bank(str(DATA / "rates.csv"))
        self.assertEqual([found.place for found in trips], ["Vienna", "Basel", "Oslo"])
        self.assertEqual(costs_by_month(trips[:1], bank), {"2026-03": 29230})


if __name__ == "__main__":
    unittest.main()
