import unittest
from pathlib import Path

from shop.catalog import UnknownProduct
from shop.files import load_catalog
from shop.home import front_page
from shop.pages import category_page, menu, product_page

PRODUCTS = Path(__file__).parent.parent / "data" / "products.csv"


class PagesTest(unittest.TestCase):
    def setUp(self):
        self.catalog = load_catalog(PRODUCTS)

    def test_category_is_sorted_by_name(self):
        page = category_page(self.catalog, "writing-paper")
        self.assertEqual(page["title"], "Writing paper")
        self.assertEqual([card["name"] for card in page["cards"]], ["Blotting paper", "Letter paper"])

    def test_menu_entry(self):
        self.assertIn({"category": "pens", "title": "Pens", "total": 3}, menu(self.catalog))

    def test_newest_products_come_first(self):
        new = front_page(self.catalog, places=3)["new"]
        self.assertEqual([card["sku"] for card in new], ["BOX-01", "BOX-02", "PEN-03"])

    def test_price_during_a_sale(self):
        page = product_page(self.catalog, "PEN-03")
        self.assertEqual((page["price"], page["was"]), ("13.50", "18.00"))

    def test_unknown_product(self):
        with self.assertRaises(UnknownProduct):
            product_page(self.catalog, "PEN-99")


if __name__ == "__main__":
    unittest.main()
