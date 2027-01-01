import unittest
from pathlib import Path

from pollbook.loader import load_survey
from pollbook.models import NoSuchQuestion, Sheet

SPRING = Path(__file__).parent.parent / "data" / "spring.json"


class LoaderTest(unittest.TestCase):
    def setUp(self):
        self.survey = load_survey(str(SPRING))

    def test_scanned_sheet(self):
        self.assertEqual(self.survey.sheets[9],
                         Sheet("Support", {"mood": 4, "tools": 2, "commute": "bus", "wish": "Better coffee"}))

    def test_empty_answers_are_skipped(self):
        self.assertEqual(self.survey.sheets[14].answers, {"mood": 3})

    def test_question_of_another_kind(self):
        with self.assertRaises(NoSuchQuestion):
            self.survey.question("wish", "choice")


if __name__ == "__main__":
    unittest.main()
