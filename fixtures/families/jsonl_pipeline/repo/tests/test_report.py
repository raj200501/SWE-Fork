import json
import unittest
from pathlib import Path

from ingestkit.report import report_text
from ingestkit.schema import read_schema
from ingestkit.stats import ColumnStats, column_stats
from ingestkit.table import Table

SCHEMA = Path(__file__).parent.parent / "data" / "trees.schema.json"


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.table = Table(read_schema(json.loads(SCHEMA.read_text(encoding="utf-8"))))
        for key, height, dead in ((1, 12.5, 2), (2, 4.0, None), (3, 7.5, 6)):
            self.table.records.append(
                {"id": key, "species": "Field elm", "height": height, "dead_branches": dead, "remark": None})

    def test_stats(self):
        self.assertEqual(column_stats(self.table, "height"), ColumnStats(3, 0, 4.0, 12.5, 8.0, 7.5))

    def test_report(self):
        self.assertEqual(report_text(self.table).splitlines(), [
            "Street trees, north district",
            "3 records, 0 rejected",
            "Height in m: 4 to 12.5, average 8, 0 without a value",
            "Dead branches: 2 to 6, average 4, 1 without a value",
            "Questions: ines@example.org",
        ])


if __name__ == "__main__":
    unittest.main()
