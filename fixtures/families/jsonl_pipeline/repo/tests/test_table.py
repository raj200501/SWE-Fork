import unittest

from ingestkit.corrections import apply_corrections
from ingestkit.manual import add_record
from ingestkit.schema import Field, Schema
from ingestkit.table import Rejection, Table

SCHEMA = Schema("Trees", (Field("id", "int", "Tree"), Field("species", "text", "Species"),
                          Field("height", "float", "Height in m")))


class TableTest(unittest.TestCase):
    def setUp(self):
        self.table = Table(SCHEMA)
        add_record(self.table, {"id": 12, "species": "Sweet gum", "height": 9.5})

    def test_a_key_is_used_only_once(self):
        add_record(self.table, {"id": 12, "species": "Ginkgo", "height": 3.5})
        self.assertEqual(self.table.records, [{"id": 12, "species": "Sweet gum", "height": 9.5}])
        self.assertEqual(self.table.rejected, [Rejection(None, "id: already in the table")])

    def test_corrections(self):
        changed = apply_corrections(self.table, '{"id": 12, "height": 10.5}\n{"id": 13, "height": 2.5}\n')
        self.assertEqual(changed, 1)
        self.assertEqual(self.table.find(12), {"id": 12, "species": "Sweet gum", "height": 10.5})
        self.assertEqual(self.table.rejected, [Rejection(2, "id: not in the table")])


if __name__ == "__main__":
    unittest.main()
