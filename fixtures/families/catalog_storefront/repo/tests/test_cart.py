import unittest
from decimal import Decimal
from pathlib import Path

from shop.cart import Cart
from shop.files import load_catalog

PRODUCTS = Path(__file__).parent.parent / "data" / "products.csv"


class CartTest(unittest.TestCase):
    def setUp(self):
        self.cart = Cart(load_catalog(PRODUCTS))

    def test_small_order_pays_for_the_parcel(self):
        self.cart.add("PEN-02")
        self.cart.add("PEN-02")
        self.assertEqual(self.cart.totals(), (Decimal("13.00"), Decimal("4.90"), Decimal("17.90")))

    def test_large_order_ships_for_free(self):
        self.cart.add("PEN-01")
        self.cart.add("BOX-02")
        self.assertEqual(self.cart.totals().shipping, 0)

    def test_remove(self):
        self.cart.add("PAP-02")
        self.cart.remove("PAP-02")
        self.assertEqual(self.cart.lines(), [])


if __name__ == "__main__":
    unittest.main()
