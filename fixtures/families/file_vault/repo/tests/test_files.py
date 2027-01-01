import unittest

from vault.errors import NameTaken, NoSuchFile
from vault.files import download, rename
from vault.notes import notes_in, save_note
from vault.storage import Vault


class FilesTest(unittest.TestCase):
    def setUp(self):
        self.vault = Vault()
        self.vault.write("team/plan.pdf", b"the plan")
        self.vault.write("team/list.txt", b"the list")

    def test_download(self):
        self.assertEqual(download(self.vault, "team/plan.pdf"), ("plan.pdf", b"the plan"))
        with self.assertRaises(NoSuchFile):
            download(self.vault, "team/other.pdf")

    def test_rename(self):
        self.assertEqual(rename(self.vault, "team/plan.pdf", "plan 2026.pdf"), "team/plan 2026.pdf")
        self.assertEqual(self.vault.paths(), ["team/list.txt", "team/plan 2026.pdf"])

    def test_rename_to_a_name_that_is_taken(self):
        with self.assertRaises(NameTaken):
            rename(self.vault, "team/plan.pdf", "list.txt")

    def test_notes(self):
        self.assertEqual(save_note(self.vault, "team/visits", "April", "Bring samples."), "team/visits/April.txt")
        save_note(self.vault, "team/visits", "April", "Bring more samples.")
        self.assertEqual(notes_in(self.vault, "team/visits"), {"April": "Bring more samples."})


if __name__ == "__main__":
    unittest.main()
