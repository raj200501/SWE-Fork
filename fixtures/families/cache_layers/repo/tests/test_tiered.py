import unittest

from cachebox.entry import Entry
from cachebox.slowstore import SlowStore
from cachebox.tiered import TieredCache


class TieredCacheTest(unittest.TestCase):
    def setUp(self):
        self.store = SlowStore()
        self.cache = TieredCache(self.store, lambda: 10)

    def test_entry_survives_a_restart(self):
        self.cache.save("colour", ["green", "blue"])
        restarted = TieredCache(self.store, lambda: 99)
        self.assertEqual(restarted.find("colour"), Entry(["green", "blue"], 10))

    def test_second_lookup_stays_in_memory(self):
        self.cache.save("colour", "green")
        restarted = TieredCache(self.store, lambda: 99)
        restarted.find("colour")
        restarted.find("colour")
        self.assertEqual(self.store.trips, 1)

    def test_dropped_entry_is_gone(self):
        self.cache.save("colour", "green")
        self.cache.drop("colour")
        self.assertIsNone(self.cache.find("colour"))


if __name__ == "__main__":
    unittest.main()
