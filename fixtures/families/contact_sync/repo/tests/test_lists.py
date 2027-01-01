import unittest
from pathlib import Path

from addressbook.badges import badge
from addressbook.birthdays import birthdays_in
from addressbook.cards import import_cards
from addressbook.mailing import recipients
from addressbook.models import Book, Contact
from addressbook.search import find

PHONE = Path(__file__).parent.parent / "data" / "phone.vcf"


class ListsTest(unittest.TestCase):
    def setUp(self):
        self.book = Book("Choir")
        import_cards(self.book, PHONE.read_text(encoding="utf-8"), "phone")

    def test_find_looks_at_names_and_addresses(self):
        self.assertEqual([contact.name for contact in find(self.book, "HOLM")], ["Greta Holm"])
        self.assertEqual([contact.name for contact in find(self.book, "example.org")], ["Hanna Ruiz", "Tomas Berg"])

    def test_birthdays(self):
        self.assertEqual(birthdays_in(self.book, 11), [(2, "Hanna Ruiz")])
        self.assertEqual(birthdays_in(self.book, 12), [])

    def test_recipients_need_an_address(self):
        book = Book("Choir", [Contact("Bo Ekman", "bo@example.com"), Contact("Stage Door", phone="555-0140")])
        self.assertEqual(recipients(book), ["Bo Ekman <bo@example.com>"])

    def test_badge(self):
        self.assertEqual(badge("Anna Maria Falk"), "Anna F.")


if __name__ == "__main__":
    unittest.main()
