"""Who has a birthday?"""
from addressbook.models import Book


def birthdays_in(book: Book, month: int) -> list[tuple[int, str]]:
    """Day and name of everybody with a birthday in this month, in calendar order."""
    born = [(contact.birthday, contact.name) for contact in book.contacts
            if contact.birthday and contact.birthday.month == month]
    return [(birthday.day, name) for birthday, name in sorted(born)]
