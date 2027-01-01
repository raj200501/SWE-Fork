import unittest
from datetime import date

from addressbook.cards import import_cards
from addressbook.mailing import add_from_mail
from addressbook.manual import add_contact
from addressbook.models import Book, Contact

FILE = """BEGIN:VCARD
VERSION:3.0
FN:Bo Ekman
EMAIL;TYPE=work:bo@example.com
BDAY:1975-11-30
NOTE:sings bass
END:VCARD
BEGIN:VCARD
TEL:555-0150
END:VCARD
"""


class ImportTest(unittest.TestCase):
    def test_cards(self):
        book = Book("Choir")
        report = import_cards(book, FILE, "phone")
        self.assertEqual(book.contacts, [Contact("Bo Ekman", "bo@example.com", "", date(1975, 11, 30), ["phone"])])
        self.assertEqual(report.added, ["Bo Ekman"])
        self.assertEqual(report.skipped, 1)

    def test_by_hand(self):
        book = Book("Choir")
        contact = add_contact(book, "Bo Ekman", phone="555-0150")
        self.assertEqual(book.contacts, [contact])
        self.assertEqual(contact.sources, ["manual"])

    def test_by_hand_needs_a_name_or_an_address(self):
        with self.assertRaises(ValueError):
            add_contact(Book("Choir"), "", phone="555-0150")

    def test_from_an_email(self):
        book = Book("Choir")
        self.assertEqual(add_from_mail(book, '"Ekman, Bo" <bo@example.com>, tilda@example.org'), 2)
        self.assertEqual([contact.name for contact in book.contacts], ["Ekman, Bo", ""])
        self.assertEqual([contact.email for contact in book.contacts], ["bo@example.com", "tilda@example.org"])


if __name__ == "__main__":
    unittest.main()
