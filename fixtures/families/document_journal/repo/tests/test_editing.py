import unittest

from draftroom.document import Document
from draftroom.editing import NoSuchLine, edit_line
from draftroom.project import Project
from draftroom.undo import NothingToUndo, undo


class EditingTest(unittest.TestCase):
    def setUp(self):
        self.tea = Document("tea", "Tea break", ["", "Boil the water.", "Wait."])
        self.project = Project()
        self.project.add(self.tea)

    def test_edit_and_undo(self):
        edit_line(self.project, "tea", 3, "Wait four minutes.")
        self.assertEqual(self.tea.lines, ["", "Boil the water.", "Wait four minutes."])
        self.assertEqual(undo(self.project), "edit_line")
        self.assertEqual(self.tea.lines, ["", "Boil the water.", "Wait."])

    def test_line_that_does_not_exist(self):
        with self.assertRaises(NoSuchLine):
            edit_line(self.project, "tea", 4, "Drink.")

    def test_nothing_to_undo(self):
        with self.assertRaises(NothingToUndo):
            undo(self.project)


if __name__ == "__main__":
    unittest.main()
