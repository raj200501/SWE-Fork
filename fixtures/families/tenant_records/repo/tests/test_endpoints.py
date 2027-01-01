import unittest
from datetime import datetime
from pathlib import Path

from records.importer import import_file
from records.labels import label_counts
from records.models import Caller
from records.reading import count_records, get_record
from records.storage import Storage
from records.writing import delete_record, restore_record, update_record

SAMPLE = Path(__file__).parent.parent / "data" / "sample.json"
PETRA = Caller("north-garage", "Petra")
BOSS = Caller("north-garage", "Sven", "admin")


class EndpointsTest(unittest.TestCase):
    def setUp(self):
        self.storage = Storage()
        import_file(self.storage, str(SAMPLE))

    def test_get(self):
        self.assertEqual(get_record(self.storage, PETRA, 6)["record"]["title"], "Car lift check")
        self.assertEqual(get_record(self.storage, PETRA, 1), {"status": 404, "error": "not_found"})

    def test_numbers(self):
        self.assertEqual(count_records(self.storage, PETRA), {"status": 200, "count": 2})
        self.assertEqual(count_records(self.storage, PETRA, "contract")["count"], 1)
        self.assertEqual(label_counts(self.storage, PETRA)["labels"], {"vehicles": 1, "machines": 1})

    def test_update(self):
        result = update_record(self.storage, PETRA, 5, {"title": "Truck insurance"})
        self.assertEqual((result["record"]["title"], result["record"]["owner"]), ("Truck insurance", "Petra"))
        self.assertEqual(update_record(self.storage, PETRA, 5, {"colour": "red"})["error"], "unknown_field")

    def test_delete_and_restore(self):
        self.assertEqual(delete_record(self.storage, PETRA, 6, datetime(2026, 3, 2, 8, 0)), {"status": 200})
        self.assertEqual(restore_record(self.storage, PETRA, 6)["error"], "admins_only")
        self.assertEqual(restore_record(self.storage, BOSS, 6)["status"], 200)
        self.assertEqual(restore_record(self.storage, BOSS, 6)["error"], "not_deleted")


if __name__ == "__main__":
    unittest.main()
