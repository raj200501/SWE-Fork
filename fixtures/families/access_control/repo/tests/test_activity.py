import unittest

from accessdesk.activity import downloads_by_person
from accessdesk.desk import Desk
from accessdesk.people import Person


class ActivityTest(unittest.TestCase):
    def test_only_downloads_count(self):
        desk = Desk()
        desk.people.add(Person("kim", "Kim Berg", "coach"))
        for action in ("download", "remove", "download"):
            desk.journal.add("kim", action, 5)
        self.assertEqual(downloads_by_person(desk), [("Kim Berg", 2)])


if __name__ == "__main__":
    unittest.main()
