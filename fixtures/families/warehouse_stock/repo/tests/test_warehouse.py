import unittest

from stockroom.errors import NotEnoughStock, UnknownItem
from stockroom.items import Item
from stockroom.warehouse import Warehouse


class WarehouseTest(unittest.TestCase):
    def setUp(self):
        self.warehouse = Warehouse("west")
        self.warehouse.add_item(Item("tape-25", "Tape, 25 mm", pack_size=12), "A-01")
        self.warehouse.put_away("tape-25", 14)

    def test_deliveries_add_up(self):
        self.warehouse.put_away("tape-25", 6)
        self.assertEqual(self.warehouse.on_hand("tape-25"), 20)

    def test_unknown_item(self):
        with self.assertRaises(UnknownItem):
            self.warehouse.put_away("rope-5", 1)

    def test_reserve_everything(self):
        self.assertEqual(self.warehouse.reserve("tape-25", 14, "Dr. Tamm").number, 1)
        self.assertEqual(self.warehouse.reservations.reserved("tape-25"), 14)

    def test_reserve_too_many(self):
        with self.assertRaises(NotEnoughStock):
            self.warehouse.reserve("tape-25", 15, "Dr. Tamm")

    def test_packs(self):
        self.assertEqual([self.warehouse.item("tape-25").packs(units) for units in (5, 24, 30)], [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
