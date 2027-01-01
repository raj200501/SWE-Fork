import unittest
from pathlib import Path

from pollbook.freetext import common_answers
from pollbook.loader import load_survey
from pollbook.overview import overview
from pollbook.session import Reader, Session
from pollbook.tally import Bar, tally
from pollbook.turnout import turnout

SPRING = Path(__file__).parent.parent / "data" / "spring.json"


class ResultsTest(unittest.TestCase):
    def setUp(self):
        self.session = Session(load_survey(str(SPRING)), Reader("Mira"))

    def test_turnout(self):
        self.assertEqual(turnout(self.session)["Sales"], 9)

    def test_tally_keeps_the_order_of_the_options(self):
        self.assertEqual(tally(self.session, "commute")[:2], [Bar("bike", 7, 44), Bar("bus", 5, 31)])

    def test_spellings_count_together(self):
        self.assertEqual(common_answers(self.session, "wish", limit=1), [("Better coffee", 6)])

    def test_overview_starts_with_the_largest_department(self):
        self.assertIn("For Mira\n\nSheets so far: Sales 9, Support 6, ", overview(self.session))


if __name__ == "__main__":
    unittest.main()
