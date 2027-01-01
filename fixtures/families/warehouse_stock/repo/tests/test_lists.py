import unittest
from pathlib import Path

from stockroom.counting import counting_list
from stockroom.loading import load_warehouses
from stockroom.reorder import reorder_list
from stockroom.report import stock_report
from stockroom.status import stock_status

SAMPLE = Path(__file__).parent.parent / "data" / "stock.json"


class ListsTest(unittest.TestCase):
    def setUp(self):
        self.north = load_warehouses(str(SAMPLE))["north"]

    def test_report(self):
        self.assertEqual(stock_report(self.north).splitlines()[:2], ["north", "bandage-10: 210 units (A-07)"])

    def test_status(self):
        self.assertEqual([stock_status(self.north, sku) for sku in ("gloves-m", "thermo-dig")], ["ok", "low"])

    def test_counting_goes_from_shelf_to_shelf(self):
        self.assertEqual([shelf for shelf, _, _ in counting_list(self.north)], ["A-03", "A-07", "B-01", "C-02"])

    def test_reorder(self):
        self.assertEqual(reorder_list(self.north)["saline-500"], 2)


if __name__ == "__main__":
    unittest.main()
