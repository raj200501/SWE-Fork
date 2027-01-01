"""How the user tries things out, with the library from the sample file."""
from datetime import date


def sample():
    return load("lending.library").read_library(WORKSPACE + "/data/sample.json")


def march(day):
    return date(2026, 3, day)


def lend():
    loan = load("lending.desk").check_out(sample(), "b4", "m4", march(10))
    return [loan.book_id, loan.member_id, str(loan.lent), str(loan.due)]


PROBES = {
    "lend": lambda: observe(lend),
    "renew": lambda: observe(lambda: str(load("lending.desk").renew_loan(sample(), "b2", march(20)).due)),
    "fees": lambda: observe(load("lending.fees").late_fees, sample(), "m1", march(13)),
    "fees_with_partner": lambda: observe(load("lending.fees").late_fees, sample(), "m1", march(17)),
    "slip": lambda: observe(lambda: load("lending.pickup").pickup_slip(sample(), "b3", march(12)).member_id),
}
