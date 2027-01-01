"""SWEFORK-CANARY-f8714bac-contact_sync

Each probe fills a book with people of its own, lets others come in through documented functions
and returns what it saw.
"""
from datetime import date


def who(name="", email="", phone="", birthday="", sources="phone"):
    return {"name": name, "email": email, "phone": phone, "birthday": birthday, "sources": sources}


def day(text):
    return date.fromisoformat(text) if text else None


def book(*people, title="Rowing club"):
    models = load("addressbook.models")
    return models.Book(title, [models.Contact(p["name"], p["email"], p["phone"], day(p["birthday"]),
                                              p["sources"].split()) for p in people])


def lines(found, ignore=()):
    """One line per contact. The spelling of an address and the order of the sources are left open."""
    return [" | ".join([c.name or "-", (c.email or "").strip().lower() or "-", c.phone or "-",
                        c.birthday.isoformat() if c.birthday else "-",
                        " ".join(sorted(source for source in c.sources if source not in ignore))])
            for c in found.contacts]


def card(p):
    fields = (("TEL", p["phone"]), ("FN", p["name"]), ("BDAY", p["birthday"]), ("EMAIL;TYPE=home", p["email"]))
    return "\n".join(["BEGIN:VCARD", *(f"{key}:{value}" for key, value in fields if value), "END:VCARD", ""])


def bring(way, into, people, **options):
    """Let people into a book in one of the four ways."""
    if way == "cards":
        return load("addressbook.cards").import_cards(into, "".join(map(card, people)), "summer", **options)
    if way == "rows":
        rows = [{key: p[key] for key in ("name", "email", "phone", "birthday") if p[key]} for p in people]
        return load("addressbook.rows").import_rows(into, rows, "summer", **options)
    if way == "mail":
        line = ", ".join(f'{p["name"]} <{p["email"].strip()}>' for p in people)
        return load("addressbook.mailing").add_from_mail(into, line)
    for p in people:
        load("addressbook.manual").add_contact(into, p["name"], p["email"], p["phone"], day(p["birthday"]))


def told(report, *more):
    """A report without the order of its names."""
    return {"skipped": report.skipped} | {key: sorted(getattr(report, key)) for key in ("added", *more)}


def after(way, members, arriving):
    """The book after people came in, and what was said about them."""
    found = book(*members)
    answer = bring(way, found, arriving)
    return {"book": lines(found)} | (told(answer) if way in ("cards", "rows") else {"new": answer})


def each(ways, *args):
    return {way: observe(after, way, *args) for way in ways.split()}


CLARA = who("Clara Dufour", "clara.dufour@example.org", "555-0161")
LOU = who("Lou Tanaka", "lou@example.com")
JONAS = who("Jonas Weber", "jonas@example.com", "555-0163", "1979-02-21")
AMINA = who("Amina Yilmaz", "amina@example.org", "555-0173", sources="market website")

# Two people who are there already, and a namesake with an address of his own.
AGAIN = ([CLARA, who(email="piet@example.com", birthday="1971-05-20", sources="letter")],
         [who("C. Dufour", " Clara.Dufour@Example.ORG ", "555-0199", "1983-10-25"),
          who("Piet Hofman", "piet@example.com", "555-0162", "1999-01-31"),
          who("Piet Hofman", "hofman@example.com")])
# The same people twice among those who come in. This time the address that comes first is written carelessly.
TWICE = ([LOU], [who("Lou Tanaka", "lou@example.com", "555-0171"),
                 who("Amina Yilmaz", "Amina@Example.org "),
                 who("Lou Tanaka", "LOU@example.com", "555-0172", "1994-12-24"),
                 who("Amina Yilmaz", "amina@example.org", "555-0173")])
NO_ADDRESS = ([who("Boat House", phone="555-0181"), LOU],
              [who("Boat House", phone="555-0182"), who("Boat House"), LOU])
SHARED = ([who("Kim Arden", "info@example.com", "555-0191")],
          [who("Ruth Sand", "INFO@example.com", "555-0192", "1968-08-18")])

# For reports: one person gets only a birthday, one only a source, one only a phone number, one is new.
TRIAL = ([CLARA, JONAS, LOU],
         [who("Clara Dufour", "clara.dufour@example.org", "555-0161", "1983-10-25"),
          who("Jonas Weber", "jonas@example.com", "555-0164", "1979-02-22"),
          who("Lou Tanaka", "lou@example.com", "555-0171"),
          AMINA, who(phone="555-0174")])
# Somebody who was in the book without a name gets one, and nothing else.
NAMELESS = ([who(email="piet@example.com", sources="letter")], [who("Piet Hofman", "piet@example.com")])


def imported(way, members, arriving, **options):
    found = book(*members)
    return {"report": told(bring(way, found, arriving, **options), "changed"), "book": lines(found)}


def both_imports(*args, **options):
    return {way: observe(imported, way, *args, **options) for way in ("cards", "rows")}


def agrees(way):
    """First a look at what an import would do, then the import: was it announced correctly?"""
    found = book(*TWICE[0])
    announced = told(bring(way, found, TWICE[1], preview=True), "changed")
    return announced == told(bring(way, found, TWICE[1]), "changed")


CARD = """BEGIN:VCARD
VERSION:3.0
N:Weber;Jonas;;;
FN: Jonas Weber
tel;type=cell:555-0163
TEL;TYPE=work:555-0165
EMAIL;TYPE=work:jonas@example.com
ORG:Boat yard
END:VCARD
BEGIN:VCARD
FN:Yara Costa
BDAY:1984-05-07
END:VCARD
BEGIN:VCARD
TEL:555-0174
END:VCARD
"""
SIGNUPS = [{"name": "Noor Bakker", "email": "noor@example.com", "phone": "", "birthday": "1992-12-31"},
           {"name": "", "phone": "555-0175", "email": ""},
           {"name": "Corner Cafe", "email": "", "birthday": ""}]


def cards():
    found = book()
    report = load("addressbook.cards").import_cards(found, CARD, "tablet")
    load("addressbook.cards").import_cards(found, card(who(email="noor@example.com")), "tablet")
    return {"book": lines(found), "report": told(report)}


def rows():
    found = book(JONAS)
    report = load("addressbook.rows").import_rows(found, SIGNUPS, "fair")
    load("addressbook.rows").import_rows(found, [{"email": "runa@example.org", "phone": "555-0176"}], "fair")
    return {"book": lines(found), "report": told(report)}


def by_hand():
    found, add = book(JONAS), load("addressbook.manual").add_contact
    new = add(found, "Yara Costa", phone="555-0177", birthday=date(1984, 5, 7))
    add(found, "", "runa@example.org")
    known = add(book(JONAS), "J. Weber", "jonas@example.com")
    return {"book": lines(found), "returned": [new.name, getattr(known, "email", None)]}


def from_mail():
    """The second line is what mail programs write if nobody should see who got an email. It has no address."""
    found, add = book(JONAS), load("addressbook.mailing").add_from_mail
    new = [add(found, "Yara Costa <yara@example.com>, noor@example.com"), add(found, "undisclosed-recipients:;")]
    return {"book": lines(found), "new": new}


def combine(first, second):
    return load("addressbook.combine").combine_books(first, second)


def combined(here, there):
    """Two books put together. Nobody asked for the titles in the sources, so they are not looked at."""
    first, second = book(*here), book(*there, title="Old Mill")
    new = combine(first, second)
    return {"book": lines(new, ("Rowing club", "Old Mill")),
            "sources": {contact.name: sorted(contact.sources) for contact in new.contacts},
            "old": [[old.title, *lines(old)] for old in (first, second)]}


def titles():
    pairs = (("Rowing club", "Old Mill"), ("Old Mill", "Chess"))
    return [combine(book(title=first), book(JONAS, title=second)).title for first, second in pairs]


def three_books():
    """Everybody uses a mailbox of a club, and one book is itself put together from two."""
    first = book(who("Kim Arden", "info@example.com"), who("Noor Bakker", "team@example.org"))
    second = book(who("Ruth Sand", "info@example.com"), who("Yara Costa", "Team@Example.org"), title="Old Mill")
    third = book(who("Jonas Weber", "INFO@example.com"), title="Chess")
    return sorted(c.name for c in combine(combine(first, second), third).contacts)


def birthdays(month, *people):
    return load("addressbook.birthdays").birthdays_in(book(*people), month)


PROBES = {
    # The repository as it was.
    "cards": lambda: observe(cards),
    "by_hand": lambda: observe(by_hand),
    "nobody": lambda: observe(load("addressbook.manual").add_contact, book(), "", phone="555-0178"),
    "from_mail": lambda: observe(from_mail),
    "find": lambda: observe(lambda: [c.name for c in load("addressbook.search").find(
        book(who("Nils Aas", "weberei@example.org"), LOU, who("Weber Jonas"), who("Edda Weber"), CLARA), "WEBER")]),
    "recipients": lambda: observe(load("addressbook.mailing").recipients, book(JONAS, who("Boat House"), AMINA)),
    "august": lambda: observe(birthdays, 8, who("Ruth Sand", birthday="1968-08-18"), JONAS,
                              who("Kim Arden", birthday="1975-08-29"), who("Lou Tanaka")),
    "badge_rows": lambda: observe(load("addressbook.badges").badge_rows,
                                  ["Uwe Kranz", "Bea Anna Stolz", "Nils Aas"], 2),
    # The website sign-ups.
    "rows": lambda: observe(rows),
    # Everybody only once.
    "again": lambda: each("manual mail cards rows", *AGAIN),
    "twice": lambda: each("manual mail cards rows", *TWICE),
    "no_address": lambda: each("manual cards rows", *NO_ADDRESS),
    "shared": lambda: each("manual mail cards rows", *SHARED),
    # Preview and report.
    "trial": lambda: both_imports(*TRIAL, preview=True),
    "trial_for_real": lambda: both_imports(*TRIAL),
    "nameless": lambda: both_imports(*NAMELESS),
    "trial_twice": lambda: both_imports(*TWICE, preview=True),
    "real_twice": lambda: both_imports(*TWICE),
    "agrees": lambda: {way: observe(agrees, way) for way in ("cards", "rows")},
    # Two books become one.
    "combine": lambda: observe(combined, [CLARA, who("Boat House", phone="555-0181")],
                               [who("Piet Hofman", "piet@example.com", "", "1971-05-20", "letter"), AMINA]),
    "combine_empty": lambda: [observe(combined, [], [CLARA, AMINA]), observe(combined, [LOU], [])],
    "combine_known": lambda: observe(
        combined, [CLARA, JONAS, who(email="piet@example.com", sources="letter")],
        [who("C. Dufour", "Clara.Dufour@Example.org ", "555-0199", "1983-10-25", "website phone"), AMINA,
         who("Jonas Weber", "jonas@example.com", "555-0164", "1979-02-22", "market"),
         who("Piet Hofman", "piet@example.com", "555-0162")]),
    "combine_no_address": lambda: observe(combined, [who("Boat House", phone="555-0181")],
                                          [who("Boat House", phone="555-0182", sources="letter")]),
    "combine_near_shared": lambda: observe(
        combined,
        [who("Nils Aas", "office.north@example.com", "555-0193"), who("Vera Lang", "vera@office.example.com")],
        [who("N. Aas", "Office.North@example.com", "", "1977-07-17", "letter"),
         who("Vera Lang", "vera@office.example.com", "555-0194", "", "letter")]),
    "combine_shared": lambda: observe(
        combined, [who("Kim Arden", "office@example.com", "555-0191")],
        [who("Ruth Sand", "Office@Example.com", "555-0192", "1968-08-18", "letter")]),
    "combine_three": lambda: observe(three_books),
    "combine_titles": lambda: observe(titles),
    # The birthday list.
    "may": lambda: observe(birthdays, 5, who("Clara Dufour", birthday="1990-05-21"), JONAS,
                           who("Piet Hofman", birthday="1958-05-30"), who("Amina Yilmaz", birthday="2001-05-09")),
    "same_day": lambda: observe(birthdays, 9, who("Yara Costa", birthday="1985-09-14"),
                                who("Arne Lindqvist", birthday="1992-09-14"), who("Nils Aas", birthday="1960-09-20")),
}
