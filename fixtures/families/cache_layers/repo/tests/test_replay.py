import unittest
from pathlib import Path

from cachebox.replay import load_visits, replay

SAMPLE = Path(__file__).parent.parent / "data" / "visits.json"


class ReplayTest(unittest.TestCase):
    def test_every_page_is_rendered_once(self):
        rendered, numbers = replay(load_visits(str(SAMPLE)))
        self.assertEqual(rendered, ["/welcome", "/night-shift", "/holidays"])
        self.assertEqual(numbers["store_entries"], 3)


if __name__ == "__main__":
    unittest.main()
