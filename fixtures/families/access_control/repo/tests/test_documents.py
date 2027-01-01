import unittest
from pathlib import Path

from accessdesk.actions import download, remove
from accessdesk.browse import browse
from accessdesk.desk import load_desk
from accessdesk.errors import PermissionDenied, UnknownDocument
from accessdesk.sharing import received, share

CLUB = Path(__file__).parent.parent / "data" / "club.json"


class DocumentsTest(unittest.TestCase):
    def setUp(self):
        self.desk = load_desk(CLUB)

    def test_download(self):
        self.assertEqual(download(self.desk, "mira", 103),
                         ("103-indoor-training.txt", b"Tuesdays at six in the gym."))

    def test_members_only_read(self):
        with self.assertRaises(PermissionDenied):
            download(self.desk, "ted", 101)

    def test_removed_document_is_gone(self):
        remove(self.desk, "mira", 101)
        with self.assertRaises(UnknownDocument):
            self.desk.documents.get(101)
        self.assertEqual(len(self.desk.journal.entries), 1)

    def test_folder_is_sorted_by_title(self):
        rows = browse(self.desk, "anouk", "training")
        self.assertEqual([(row["title"], row["owner"]) for row in rows],
                         [("Indoor training", "Anouk Petit"), ("Training plan for beginners", "Jonas Weck")])

    def test_share(self):
        share(self.desk, "mira", 101, "lea")
        self.assertEqual(received(self.desk, "lea"), [101, 103])

    def test_only_owners_share(self):
        with self.assertRaises(PermissionDenied):
            share(self.desk, "anouk", 101, "lea")


if __name__ == "__main__":
    unittest.main()
