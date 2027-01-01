import unittest
from pathlib import Path

from helpdesk.listing import ticket_list
from helpdesk.search import search_tickets
from helpdesk.store import load_store
from helpdesk.text import shorten

SAMPLE = Path(__file__).parent.parent / "data" / "sample.json"


class PagesTest(unittest.TestCase):
    def setUp(self):
        self.store = load_store(str(SAMPLE))

    def test_list_shows_last_message(self):
        self.assertEqual(ticket_list(self.store, "c1")[0],
                         "#2 [open] Invoice for February - Could you send me the invoice as a PDF?")

    def test_search_ignores_case(self):
        self.assertEqual(search_tickets(self.store, "c1", "INVOICE"), [2])

    def test_shorten(self):
        self.assertEqual(shorten("one two three", 10), "one two...")


if __name__ == "__main__":
    unittest.main()
