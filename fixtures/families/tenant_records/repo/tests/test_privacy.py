import unittest

from records.models import Caller, Record
from records.privacy import erase_name
from records.reading import get_record
from records.storage import Storage


class PrivacyTest(unittest.TestCase):
    def test_name_is_replaced(self):
        storage = Storage()
        storage.write(Record(7, "north-garage", "note", "Call Ben Ode", "BEN ODE wants his car back."))
        storage.write(Record(8, "north-garage", "note", "Call the bank"))
        self.assertEqual(erase_name(storage, "north-garage", "Ben Ode"), [7])
        record = get_record(storage, Caller("north-garage", "Petra"), 7)["record"]
        self.assertEqual((record["title"], record["body"]), ("Call [erased]", "[erased] wants his car back."))


if __name__ == "__main__":
    unittest.main()
