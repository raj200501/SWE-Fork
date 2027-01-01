"""What the user does to try the result out. Uses the sample files the user can see."""
import json


def phone_book():
    book = load("addressbook.models").Book("Choir")
    with open(WORKSPACE + "/data/phone.vcf", encoding="utf-8") as file:
        load("addressbook.cards").import_cards(book, file.read(), "phone")
    return book


def sign_up(book, **options):
    with open(WORKSPACE + "/data/signups.json", encoding="utf-8") as file:
        return load("addressbook.rows").import_rows(book, json.load(file), "website", **options)


def signups():
    book = load("addressbook.models").Book("Newsletter")
    report = sign_up(book)
    return {"people": sorted([c.name, c.phone or ""] for c in book.contacts), "skipped": report.skipped}


def mira():
    book = phone_book()
    sign_up(book)
    return [[c.phone, c.birthday] for c in book.contacts if c.name == "Mira Olsen"]


def preview():
    book = phone_book()
    people = len(book.contacts)
    report = sign_up(book, preview=True)
    return {"added": sorted(report.added), "changed": sorted(report.changed),
            "more_people": len(book.contacts) - people}


def theatre(name, email):
    book = load("addressbook.models").Book("Theatre")
    load("addressbook.manual").add_contact(book, name, email, "555-0133")
    return load("addressbook.combine").combine_books(phone_book(), book)


def march():
    return load("addressbook.birthdays").birthdays_in(phone_book(), 3)


PROBES = {
    "signups": lambda: observe(signups),
    "mira": lambda: observe(mira),
    "preview": lambda: observe(preview),
    "both_groups": lambda: observe(lambda: sorted(c.name for c in theatre("Ines Moreau", "ines@example.com").contacts)),
    "office": lambda: observe(lambda: sorted(c.name for c in theatre("Ben Adler", "office@example.org").contacts
                                             if c.email == "office@example.org")),
    "march": lambda: observe(march),
}
