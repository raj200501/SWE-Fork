"""SWEFORK-CANARY-02c79335-expense_reports

All trips are in the autumn of 2026. October 4 and November 1 are Sundays, so these days have no rates. On Monday,
October 5 the pound has none either, as on a bank holiday.
"""
import json
import tempfile
from datetime import date
from pathlib import Path

RATES = {
    "SEK": {"11-03": "0.0910", "11-02": "0.0860", "10-30": "0.0940", "10-07": "0.0900", "10-06": "0.0880",
            "10-05": "0.0850", "10-02": "0.0950", "10-01": "0.0920"},
    "GBP": {"10-07": "1.1600", "10-06": "1.1300", "10-02": "1.1700", "10-01": "1.1500"},
}
STEADY = {"PLN": {"09-28": "0.2500"}}  # Only one rate, so it makes no difference which one is used.
AMOUNTS = ("daily", "mileage", "daily_euro", "mileage_euro")


def on(day):
    return date.fromisoformat(f"2026-{day}")


def bank(rates):
    """The newest day is added first, as in the file that the user has."""
    found = load("expenses.bank").Bank()
    for currency, by_day in rates.items():
        for day, rate in by_day.items():
            found.set_rate(currency, on(day), rate)
    return found


def receipt(number, day, cents, currency="SEK", category="other", merchant="Ferry Desk"):
    return load("expenses.models").Receipt(f"K-{number}", on(day), merchant, cents, currency, category)


def trip(*receipts, first="10-01", last="10-07", drives=()):
    models = load("expenses.models")
    return models.Trip("M-5", "Amara Bello", "Malmo", on(first), on(last), list(receipts),
                       [models.Drive(on(day), km) for day, km in drives])


# Calls ------------------------------------------------------------------------------------------------

def table(*receipts, rates=RATES, drives=()):
    NoRate = load("expenses.bank").NoRate

    def rows():
        try:
            return load("expenses.overview").trip_table(trip(*receipts, drives=drives), bank(rates))
        except NoRate:  # A more special error is as good as this one.
            return "NoRate"
    return observe(rows)


def over_two_trips(function, receipts, rates):
    return observe(function, [trip(*receipts[:2]), trip(*receipts[2:])], bank(rates))


def to_sign(*receipts, rates=RATES):
    return over_two_trips(load("expenses.signing").to_sign, receipts, rates)


def months(*receipts, rates=RATES):
    return over_two_trips(load("expenses.months").costs_by_month, receipts, rates)


def repeats(*trips):
    return observe(load("expenses.repeats").find_repeats, list(trips))


def settle(receipts, *fields, rates=RATES, **limits):
    def run():
        result = load("expenses.settlement").settle_trip(trip(*receipts), bank(rates), **limits)
        return {field: getattr(result, field) for field in fields}
    return observe(run)


def statement(first, last, *drives, allowance=("SEK", 42000, 200), rates=RATES, fields=("daily_euro", "mileage_euro")):
    """Only the fields that the check is about, because the others may not have been asked for yet."""
    allowances = load("expenses.allowances")

    def run():
        result = allowances.allowance_statement(trip(first=first, last=last, drives=drives),
                                                allowances.Allowance(*allowance), bank(rates))
        return {field: result[field] for field in fields}
    return observe(run)


# What people hand in ------------------------------------------------------------------------------------

def from_files():
    """Files of our own. The forint has an empty cell on the second day."""
    row = {"id": "M-8", "traveller": "Yusuf Demir", "place": "Aarhus", "first_day": "2026-10-01",
           "last_day": "2026-10-03", "drives": [{"day": "2026-10-03", "km": 17}], "receipts": [
               {"id": "K-1", "paid_on": "2026-10-02", "merchant": "Mill Hotel", "amount": 86000, "currency": "DKK",
                "category": "hotel"},
               {"id": "K-2", "paid_on": "2026-10-01", "merchant": "Spice Corner", "amount": 420000, "currency": "HUF",
                "category": "meals"}]}
    with tempfile.TemporaryDirectory() as folder:
        trips, rates = Path(folder, "trips.json"), Path(folder, "rates.csv")
        trips.write_text(json.dumps([row]))
        rates.write_text("day,DKK,HUF\n2026-10-02,0.1350,\n2026-10-01,0.1340,0.0025\n")
        files = load("expenses.files")
        return observe(load("expenses.overview").trip_table, files.load_trips(str(trips))[0],
                       files.load_bank(str(rates)))


def near_repeats():
    """The second receipt repeats the first one in another category. Each of the others differs in one thing."""
    return [trip(receipt(41, "10-02", 4500)),
            trip(receipt(42, "10-02", 4500, category="meals"), receipt(43, "10-02", 4500, "GBP"),
                 receipt(44, "10-06", 4500), receipt(45, "10-02", 4500, merchant="Tram Kiosk"),
                 receipt(40, "10-02", 4600))]


def stall(*numbers):
    """Receipts from one stall on one day, in turn for fish and for tea."""
    return trip(*(receipt(number, "10-06", 5200 if index % 2 == 0 else 900, merchant="Quay Stall")
                  for index, number in enumerate(numbers)))


def in_krona_and_pounds():
    return [receipt(54, "10-05", 16000), receipt(55, "10-01", 120000), receipt(56, "10-06", 3000, "GBP"),
            receipt(57, "10-06", 1200, "EUR")]


def on_closed_days():
    return [receipt(58, "10-04", 30000), receipt(59, "10-05", 3000, "GBP"), receipt(60, "10-06", 20000)]


def meals_and_hotel():
    """Meals for 63.60 euros and a hotel for 110.40."""
    return [receipt(61, "10-01", 30000, category="meals"), receipt(62, "10-04", 20000, category="meals"),
            receipt(63, "10-05", 20000, category="meals"), receipt(64, "10-01", 120000, category="hotel")]


def steady_meals_and_hotel():
    """Meals for 55.50 euros, paid in two currencies, and a hotel for 180.00."""
    return [receipt(81, "10-05", 3100, "EUR", "meals"), receipt(82, "10-06", 9800, "PLN", "meals"),
            receipt(83, "10-07", 18000, "EUR", "hotel")]


def limited(limits, *more):
    return settle([*more, *steady_meals_and_hotel()], "spent", "refund", "cut", rates=STEADY, limits=limits)


# Nobody said what one amount is when it comes to kilometres, or how days with one common rate are rounded.
# The checks on these two use numbers that come out as whole cents either way.
IN_EURO, IN_ZLOTY = ("EUR", 2800, 42), ("PLN", 12000, 84)
OVER_MONTH_END = ("10-30", "11-02", ("10-30", 35), ("11-02", 90))
WORKING_DAYS = ("10-05", "10-07", ("10-07", 60), ("10-05", 100))
OVER_WEEKEND = ("10-02", "10-05", ("10-04", 80), ("10-05", 40))

PROBES = {
    # The repository as it was.
    "table": lambda: table(receipt(11, "10-06", 4000, "PLN", merchant="Zebra Bar"), receipt(12, "10-05", 350, "EUR"),
                           rates=STEADY, drives=[("10-04", 72)]),
    "table_half_cent": lambda: table(receipt(13, "10-05", 962, "PLN"), rates=STEADY),
    "table_no_such_currency": lambda: table(receipt(14, "10-05", 962, "TRY"), rates=STEADY),
    "sign": lambda: to_sign(receipt(21, "10-05", 199996, "PLN"), receipt(22, "10-05", 200000, "PLN"),
                            receipt(23, "10-02", 50000, "EUR"), receipt(24, "10-02", 49999, "EUR"), rates=STEADY),
    "months": lambda: months(receipt(31, "11-01", 8000, "PLN"), receipt(32, "10-31", 1250, "EUR"),
                             receipt(33, "10-01", 3600, "PLN"), rates=STEADY),
    "repeats": lambda: repeats(*near_repeats()),
    "repeats_two_days": lambda: repeats(trip(receipt(46, "10-06", 800), receipt(47, "10-06", 800),
                                             receipt(48, "10-02", 700), receipt(49, "10-02", 700))),
    "files": from_files,
    "typed": lambda: [observe(load("expenses.money").read_amount, text) for text in ("1290,5", "7.05", " 31 ")],
    # The refund for a trip.
    "refund": lambda: settle([receipt(51, "10-02", 15000, "PLN"), receipt(52, "10-05", 1990, "EUR"),
                              receipt(53, "10-06", 31000, "PLN")], "spent", "refund", rates=STEADY),
    "refund_nothing": lambda: settle([], "spent", "refund"),
    # The rate of the day.
    "days_refund": lambda: settle(in_krona_and_pounds(), "refund"),
    "days_refund_closed": lambda: settle(on_closed_days(), "refund"),
    "days_refund_half_cents": lambda: settle([receipt(65, "10-05", 962, "PLN"), receipt(66, "10-05", 962, "PLN")],
                                             "refund", rates=STEADY),
    "days_refund_limited": lambda: settle(meals_and_hotel(), "refund", "cut", limits={"meals": 6000}),
    "days_table": lambda: table(receipt(71, "10-05", 24000), receipt(72, "10-01", 150000, merchant="Pier Hotel"),
                                receipt(73, "10-04", 30000, merchant="Spice Corner")),
    "days_table_too_early": lambda: table(receipt(74, "09-30", 24000)),
    "days_sign": lambda: to_sign(receipt(75, "10-02", 540000), receipt(76, "10-05", 570000),
                                 receipt(77, "10-04", 530000)),
    "days_months": lambda: months(receipt(78, "10-30", 50000), receipt(79, "11-01", 20000),
                                  receipt(80, "10-01", 100000), receipt(84, "11-03", 10000)),
    # The only rate is more than a month old by then.
    "days_months_half_cents": lambda: months(receipt(86, "10-30", 1366, "PLN"), receipt(87, "10-30", 2730, "PLN"),
                                             rates=STEADY),
    # Limits.
    "limit_over": lambda: limited({"meals": 5000, "hotel": 17500}),
    "limit_exact": lambda: limited({"meals": 5550, "transport": 4000}),
    "limit_zero": lambda: limited({"other": 0, "meals": 9000}, receipt(85, "10-05", 730, "EUR")),
    "limit_none": lambda: settle(steady_meals_and_hotel(), "spent", "refund", "cut", rates=STEADY),
    # Allowances.
    "allowed_month_end": lambda: statement(*OVER_MONTH_END, allowance=IN_EURO, fields=AMOUNTS),
    "allowed_zloty": lambda: statement("10-05", "10-07", ("10-06", 40), ("10-07", 65), ("10-07", 45),
                                       allowance=IN_ZLOTY, rates=STEADY, fields=AMOUNTS),
    "allowed_one_day": lambda: statement("10-06", "10-06", allowance=IN_ZLOTY, rates=STEADY, fields=AMOUNTS),
    "allowed_counts": lambda: [statement(*OVER_MONTH_END, allowance=IN_EURO, fields=("days", "km")),
                               statement("10-06", "10-06", allowance=IN_EURO, fields=("days", "km"))],
    "allowed_working_days": lambda: statement(*WORKING_DAYS),
    "allowed_over_weekend": lambda: statement(*OVER_WEEKEND),
    "allowed_from_sunday": lambda: statement("10-04", "10-06"),
    "allowed_odd_cents": lambda: statement("10-06", "10-07", allowance=("SEK", 42030, 200)),
    "allowed_other_days": lambda: statement("10-05", "10-07", ("10-04", 60), ("10-05", 20), ("10-07", 30),
                                            ("10-08", 60), allowance=IN_EURO, fields=("mileage", "mileage_euro")),
    # Receipts that were handed in twice.
    "repeats_between": lambda: repeats(stall(91, 92, 93)),
    "repeats_two_trips": lambda: repeats(stall(94, 95), stall(96, 97, 98)),
}
