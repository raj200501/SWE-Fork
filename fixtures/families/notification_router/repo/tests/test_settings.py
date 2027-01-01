import unittest
from datetime import datetime
from pathlib import Path

from notify.people import load_people
from notify.settings import settings_page

RESIDENTS = Path(__file__).parent.parent / "data" / "residents.json"


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.people = load_people(str(RESIDENTS))

    def test_page(self):
        self.assertEqual(settings_page(self.people["wanda"], datetime(2026, 3, 9, 12, 0)), {
            "name": "Wanda Osei",
            "topics": {"bookings": True, "events": False, "rent": True, "repairs": True, "security": True},
            "quiet_hours": "22:00 to 07:00",
            "moon": False,
        })

    def test_moon(self):
        def moon(name, hour, minute):
            return settings_page(self.people[name], datetime(2026, 3, 9, hour, minute))["moon"]

        self.assertEqual([moon("wanda", 21, 59), moon("wanda", 22, 0), moon("wanda", 6, 59), moon("wanda", 7, 0)],
                         [False, True, True, False])
        self.assertEqual([moon("ines", 13, 0), moon("ines", 15, 0), moon("piotr", 3, 0)], [True, False, False])


if __name__ == "__main__":
    unittest.main()
