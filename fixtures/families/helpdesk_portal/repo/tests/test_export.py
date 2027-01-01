import unittest

from helpdesk.export import export_csv
from helpdesk.models import Ticket
from helpdesk.store import Store


class ExportTest(unittest.TestCase):
    def test_one_row_per_ticket(self):
        store = Store()
        store.add_ticket(Ticket(5, "c9", "Broken chair"))
        self.assertEqual(export_csv(store), "id,customer,subject,status,messages\n5,c9,Broken chair,open,0\n")


if __name__ == "__main__":
    unittest.main()
