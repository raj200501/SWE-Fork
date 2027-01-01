import unittest
from pathlib import Path

from vault.display import archive_label, size_label
from vault.listing import folder_page
from vault.packing import pack
from vault.storage import load_vault
from vault.usage import folder_size, over_limit

SAMPLE = Path(__file__).parent.parent / "data" / "sample.json"


class FoldersTest(unittest.TestCase):
    def setUp(self):
        self.vault = load_vault(str(SAMPLE))

    def test_page(self):
        self.assertEqual(folder_page(self.vault), {"folders": ["clients", "team"], "files": []})
        self.assertEqual(folder_page(self.vault, "team"),
                         {"folders": ["visits"], "files": ["holidays.xlsx", "minutes.txt"]})

    def test_pack(self):
        archive = pack(self.vault, "clients/rowan")
        self.assertEqual(archive.name, "rowan")
        self.assertEqual([name for name, _ in archive.entries],
                         ["brief.pdf", "photos/entrance.jpg", "photos/hall.jpg"])
        self.assertEqual(archive_label(archive), "rowan (180 B)")

    def test_sizes(self):
        self.assertEqual(folder_size(self.vault, "clients/kestrel"), 77)
        self.assertEqual(over_limit(self.vault), {})
        self.assertEqual(size_label(12_540), "12.5 KB")


if __name__ == "__main__":
    unittest.main()
