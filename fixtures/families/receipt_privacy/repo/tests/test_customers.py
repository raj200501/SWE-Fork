import unittest
from datetime import date

from receipts.errors import NotPaid
from receipts.mail import confirmation
from receipts.models import Contact, Line, Order
from receipts.pickup import pickup_rows
from receipts.store import OrderStore
from receipts.tracking import tracking_page

NOOR = Contact("Noor Said", "noor.said@example.com")
LINES = [Line("Teapot", 2, 2500), Line("Shipping", 1, 490)]


class CustomersTest(unittest.TestCase):
    def test_confirmation(self):
        mail = confirmation(Order("T-1", date(2026, 1, 9), NOOR, LINES))
        self.assertEqual(mail.subject, "Your order T-1")
        self.assertIn("- 2 x Teapot: 50.00\n- 1 x Shipping: 4.90\nTotal: 54.90\n", mail.body)

    def test_no_confirmation_before_payment(self):
        with self.assertRaises(NotPaid):
            confirmation(Order("T-2", date(2026, 1, 9), NOOR, LINES, "open"))

    def test_parcel_for_a_kiosk(self):
        store = OrderStore()
        store.add(Order("T-3", date(2026, 1, 9), NOOR, LINES, "shipped", kiosk="Harbour"))
        self.assertEqual(tracking_page(store, "T-3")["hint"], "Please collect it at our kiosk Harbour.")
        self.assertEqual([row[:2] for row in pickup_rows(store, "Harbour")], [("T-3", "Noor Said")])


if __name__ == "__main__":
    unittest.main()
