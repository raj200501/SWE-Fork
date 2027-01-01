import unittest
from pathlib import Path

from helpdesk.store import UnknownTicket, load_store

SAMPLE = Path(__file__).parent.parent / "data" / "sample.json"


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.store = load_store(str(SAMPLE))

    def test_latest_activity_comes_first(self):
        self.assertEqual([t.id for t in self.store.tickets_of("c1")], [2, 1])

    def test_unknown_ticket(self):
        with self.assertRaises(UnknownTicket):
            self.store.ticket(99)


if __name__ == "__main__":
    unittest.main()
