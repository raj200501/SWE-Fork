import unittest
from pathlib import Path

from receipts.errors import AccountNotFound, OrderNotFound
from receipts.store import load_orders

SAMPLE = Path(__file__).parent.parent / "data" / "orders.json"


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.store = load_orders(str(SAMPLE))

    def test_reads_the_file(self):
        order = self.store.order("L-2041")
        self.assertEqual(order.total, 3070)
        self.assertEqual(order.account, self.store.account("acc-1"))
        self.assertEqual(len(list(self.store)), 6)

    def test_not_found(self):
        with self.assertRaises(OrderNotFound):
            self.store.order("L-1")
        with self.assertRaises(AccountNotFound):
            self.store.account("acc-9")


if __name__ == "__main__":
    unittest.main()
