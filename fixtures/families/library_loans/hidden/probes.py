"""SWEFORK-CANARY-eb3f88e2-library_loans

Each probe tries a few situations. Every one of them opens a small library of its own, calls
documented functions and returns what it saw.
"""
from datetime import date, timedelta

DAILY = ((), ())                                           # Never closed.
SUNDAYS = ((6,), ())
TOWN = ((2, 6), ())                                        # Closed on Wednesdays and Sundays.
MILL = ((6,), ((date(2027, 12, 23), date(2028, 1, 3)),))   # Closed on Sundays and around New Year.

BOOKS = (("k1", "Lanterns", "Vera Moss"), ("k2", "Night Ferry", "Ola Brandt"), ("k3", "Clay and Fire", "Ruth Amari"),
         ("g1", "Tidal Charts", "Ann Loo", "Harbour Library"))
MEMBERS = (("p1", "Noor Haas"), ("p2", "Felix Umar"), ("p3", "Tess Albin", True), ("p4", "Ivy Brook"))


def sep(day):
    return date(2027, 9, day)


def octo(day):
    return date(2027, 10, day)


def branch(place, *loans, lent=None):
    """A library with the books and members from above. A loan is (book, member, due)."""
    models, (weekdays, breaks) = load("lending.models"), place
    opening = load("lending.opening").Opening(frozenset(weekdays), breaks)
    library = load("lending.library").Library(opening)
    library.books = {row[0]: models.Book(*row) for row in BOOKS}
    library.members = {row[0]: models.Member(*row) for row in MEMBERS}
    for book, member, due in loans:
        library.record(models.Loan(book, member, lent or due - timedelta(days=21), due))
    return library


def waiting(library, book, *requests):
    """People who wait for the book, in this order. A request is (member, last day or None)."""
    for index, (member, needed_by) in enumerate(requests):
        library.waitlist.add(book, load("lending.waitlist").Request(member, date(2027, 8, 20 + index), needed_by))
    return library


def facts(loan):
    return [loan.book_id, loan.member_id, str(loan.lent), str(loan.due)]


def lend():
    check_out, library = load("lending.desk").check_out, branch(DAILY, ("k3", "p1", sep(20)))
    return {"returned": observe(lambda: facts(check_out(library, "k1", "p2", date(2027, 12, 15)))),
            "recorded": observe(lambda: facts(library.loans["k1"])),
            "refused": [observe(check_out, library, book, member, sep(6))
                        for book, member in (("k3", "p2"), ("k9", "p2"), ("k2", "p9"))]}


def due_date(place, book, day):
    return observe(lambda: str(load("lending.desk").check_out(branch(place), book, "p2", day).due))


def overview(place, day, *loans):
    rows = load("lending.shelf").shelf_overview(branch(place, *loans), day)
    return [[row.title, row.member_id, row.due and str(row.due), row.days_left] for row in rows]


def days_left(place, day, *loans):
    return observe(lambda: {title: left for title, _, due, left in overview(place, day, *loans) if due})


def slip(library, day, book="k1"):
    """The slip as a list, or None if nobody is waiting."""
    found = load("lending.pickup").pickup_slip(library, book, day)
    return found and [found.book_id, found.member_id, str(found.keep_until)]


def two_slips():
    library = waiting(branch(DAILY), "k1", ("p2", None))
    return [slip(library, sep(11)), slip(library, sep(12))]


def soon(place, day, *loans):
    return observe(load("lending.reminders").due_soon, branch(place, *loans), day)


def taken(times, *requests):
    """Who gets the book if it comes back several times on 14 September."""
    library = waiting(branch(DAILY), "k1", *requests)
    return observe(lambda: [library.waitlist.take_next("k1", sep(14)) for _ in range(times)])


def renew(place, lent, due, day, book="k1"):
    """The due date of the returned loan and of the one in the library, after one renewal."""
    library = branch(place, (book, "p1", due), lent=lent)
    return observe(lambda: [str(load("lending.desk").renew_loan(library, book, day).due),
                            str(library.loans[book].due)])


def renew_refused(lent, due, day):
    """What happens, and the due date that the library has after that."""
    library = branch(DAILY, ("k1", "p1", due), lent=lent)
    return [observe(load("lending.desk").renew_loan, library, "k1", day), str(library.loans["k1"].due)]


def fees(place, day, *loans, member="p1"):
    return observe(load("lending.fees").late_fees, branch(place, *loans), member, day)


BEFORE, AFTER = date(2027, 12, 22), date(2028, 1, 4)  # The last open day before the break and the first one after it.

PROBES = {
    # The repository as it was.
    "door_sign": lambda: [branch(MILL).opening.door_sign(day) for day in (date(2027, 12, 21), date(2028, 1, 8))],
    "overview": lambda: overview(DAILY, sep(14), ("k1", "p1", sep(20)), ("k2", "p2", sep(11)), ("g1", "p1", sep(14))),
    "slips": two_slips,
    "due_soon": lambda: soon(DAILY, sep(14), ("k1", "p2", sep(13)), ("k2", "p1", sep(16)), ("k3", "p1", sep(14)),
                             ("g1", "p2", sep(17))),
    "in_line": lambda: {"order": taken(4, ("p1", None), ("p2", sep(14)), ("p4", None)),
                        "last_day": [taken(1, ("p1", sep(13))), taken(1, ("p1", sep(14)))]},
    "record_refused": lambda: [observe(branch(DAILY, ("k1", "p1", sep(20))).record, load("lending.models").Loan(
        book, "p2", sep(6), sep(27))) for book in ("k1", "k9")],
    "labels": lambda: observe(load("lending.labels").label_rows, list(branch(DAILY).books.values()), across=3),
    "lend": lend,
    # Days on which the library is closed.
    "closed_lend": lambda: {"week": due_date(TOWN, "k1", sep(6)), "break": due_date(MILL, "k2", date(2027, 12, 10)),
                            "partner": due_date(TOWN, "g1", sep(9))},
    "closed_overview": lambda: {"own": days_left(TOWN, sep(14), ("k1", "p1", sep(20)), ("k2", "p2", sep(11))),
                                "partner": days_left(TOWN, sep(14), ("g1", "p4", sep(24))),
                                "partner_late": days_left(TOWN, sep(14), ("g1", "p4", sep(11)))},
    "closed_slip": lambda: {
        "week": observe(lambda: slip(waiting(branch(TOWN), "k1", ("p4", None)), sep(11))),
        "break": observe(lambda: slip(waiting(branch(MILL), "g1", ("p4", None)), date(2027, 12, 21), "g1"))},
    "closed_due_soon": lambda: {
        "week": soon(TOWN, sep(14), ("k1", "p1", sep(14)), ("k2", "p2", sep(17)), ("k3", "p4", sep(18))),
        "break": soon(MILL, BEFORE, ("k1", "p1", BEFORE), ("g1", "p2", date(2028, 1, 5)),
                      ("k3", "p4", date(2028, 1, 6)))},
    "closed_renew": lambda: {"once": renew(SUNDAYS, sep(6), sep(30), sep(28)),
                             "limit": renew(SUNDAYS, sep(6), octo(16), octo(5)),
                             "partner": renew(TOWN, sep(9), octo(8), octo(1), book="g1")},
    "closed_fees": lambda: {"week": fees(TOWN, sep(14), ("k1", "p1", sep(11)), ("k2", "p1", sep(2))),
                            "sunday": fees(TOWN, sep(12), ("k1", "p1", sep(11)), ("k2", "p1", sep(10))),
                            "break": fees(MILL, AFTER, ("k3", "p4", BEFORE), member="p4"),
                            # 24 days late, but open on only 17 of them, so this is not yet the most a book can cost.
                            "long": fees(TOWN, octo(11), ("k1", "p1", sep(17))),
                            "partner": fees(TOWN, sep(14), ("g1", "p1", sep(11)))},
    # Renewals. Near the limit, the old due date is 30, 31 and 35 days after the day of the loan.
    "renew": lambda: {"early": renew(DAILY, sep(6), sep(27), sep(20)),
                      "on_due_date": renew(DAILY, sep(6), sep(27), sep(27)),
                      "near_limit": [renew(DAILY, sep(6), due, sep(20)) for due in (octo(6), octo(7), octo(11))],
                      "refused": [renew_refused(sep(6), due, sep(28)) for due in (sep(27), octo(21))]},
    # Late fees.
    "fees": lambda: {"late": fees(DAILY, sep(14), ("k1", "p1", sep(11)), ("k2", "p1", sep(13)), ("k3", "p1", sep(14)),
                                  ("g1", "p2", sep(8))),
                     "none": fees(DAILY, sep(14), ("k1", "p1", sep(14)), ("k2", "p1", sep(15)), ("k3", "p2", sep(7))),
                     "none_partner": fees(DAILY, sep(14), ("g1", "p1", sep(14))),
                     "most": fees(DAILY, sep(30), ("k1", "p1", sep(11)), ("k2", "p1", sep(10)), ("k3", "p1", sep(9))),
                     "most_partner": fees(TOWN, octo(11), ("g1", "p1", sep(2))),
                     "junior": fees(DAILY, sep(14), ("k1", "p3", sep(11)), ("k2", "p3", sep(7)), member="p3")},
    "partner_fees": lambda: {"week": fees(TOWN, sep(14), ("g1", "p1", sep(11)), ("k1", "p1", sep(11))),
                             "sunday": fees(TOWN, sep(12), ("g1", "p1", sep(11))),
                             "break": fees(MILL, AFTER, ("g1", "p1", BEFORE))},
    # Requests that are over by 14 September.
    "old_requests": lambda: {"first": taken(3, ("p1", sep(4)), ("p2", None), ("p4", None)),
                             "first_of_two": taken(1, ("p1", sep(4)), ("p2", sep(18))),
                             "second": taken(2, ("p4", None), ("p1", sep(4)), ("p2", None)),
                             "two": taken(2, ("p1", sep(4)), ("p3", sep(11)), ("p2", None), ("p4", None))},
    "old_request_slip": lambda: slip(
        waiting(branch(DAILY), "k1", ("p1", sep(4)), ("p2", sep(14)), ("p4", None)), sep(14)),
}
