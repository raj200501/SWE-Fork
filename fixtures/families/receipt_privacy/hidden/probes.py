"""SWEFORK-CANARY-738a390f-receipt_privacy

The orders here are made up for the probes and do not occur in the repository. Nothing is judged here.
"""
import json
from datetime import date
from functools import cache

# Name, email address, phone number.
MIRA = ("Mira Kessel", "mira.kessel@example.org", "+44 20 7946 0317")
MARTEN = ("Marten Holm", "marten.holm@example.org", "+44 7700 900655")  # Same mask as Mira's address.
TOMAS = ("Tomas Reyes", "tomas.reyes@example.com", "+44 7700 900806")
QUINN = ("Quinn Adeyemi", "q@example.org", "07700 90-08-61")
THEODORA = ("Theodora Vandermeer", "thea.vandermeer@post.example.org", "+44 20 7946 0729")
FRONT_DESK = ("Front desk", "", "+44 20 7946 0488")

ONE_TOWEL = [("Tea towel", 1, 495)]


def order(number, placed, who=(), lines=ONE_TOWEL, **more):
    models = load("receipts.models")
    return models.Order(number, date.fromisoformat(placed), models.Contact(*who),
                        [models.Line(*line) for line in lines], **more)


@cache
def mira():
    """A verified account."""
    return load("receipts.models").Account("acc-58", "mira.kessel@example.org", True)


@cache
def tomas():
    return load("receipts.models").Account("acc-59", "tomas.reyes@example.com")


def shop(*orders):
    """Orders and store share their accounts, like after ``load_orders``."""
    store = load("receipts.store").OrderStore()
    for account in (mira(), tomas()):
        store.add_account(account)
    for item in orders:
        store.add(item)
    return store


# Receipt ------------------------------------------------------------------------------

def receipt(item, **options):
    return observe(load("receipts.paper").receipt_lines, item, **options)


def printed(item, **options):
    """The receipt as one text, for checks that do not care about the layout."""
    return observe(lambda: "\n".join(load("receipts.paper").receipt_lines(item, **options)))


def lengths(item, width):
    """How long each line is, no matter what it says."""
    return observe(lambda: [len(line) for line in load("receipts.paper").receipt_lines(item, width=width)])


BOWLS = [("Stoneware bowl", 2, 1850), ("Postage", 1, 420)]
BLANKET = [("Hand-woven picnic blanket", 1, 14900)]


# Mail, tracking page and pickup list --------------------------------------------------

def mail(item):
    def call():
        sent = load("receipts.mail").confirmation(item)
        return None if sent is None else {"to": sent.to, "body": sent.body}
    return observe(call)


def track(item):
    return observe(load("receipts.tracking").tracking_page, shop(item), item.number)


def pickup(*orders):
    return observe(load("receipts.pickup").pickup_rows, shop(*orders), "Old Mill")


# Order history ------------------------------------------------------------------------

def history(store, account, **options):
    """Every value that the user asked for, in the sequence of the list."""
    def call():
        return [{"number": entry["number"], "placed": entry["placed"], "total": entry["total"],
                 "contact": [entry["contact"].name, entry["contact"].email, entry["contact"].phone]}
                for entry in load("receipts.history").order_history(store, account, **options)]
    return observe(call)


def numbers(store, account, **options):
    """Only which orders are there. The sequence has its own check."""
    return observe(lambda: sorted(entry["number"] for entry in
                                  load("receipts.history").order_history(store, account, **options)))


def who(store, account):
    """Email address and phone number by order. Reads dicts too, because only the content matters here."""
    def call():
        found = {}
        for entry in load("receipts.history").order_history(store, account):
            shown = entry["contact"]
            read = shown.get if isinstance(shown, dict) else lambda name, shown=shown: getattr(shown, name)
            found[entry["number"]] = [read("email"), read("phone")]
        return found
    return observe(call)


def three_years():
    """Three orders of one account, not added by date, and two that do not belong to it."""
    return shop(order("L-761", "2026-04-18", ("Tomas Reyes",), [("Milk jug", 2, 2600)], account=tomas()),
                order("L-762", "2025-12-31", ("Ida Reyes",), [("Egg cup", 6, 325)], account=tomas()),
                order("L-764", "2026-02-02", ("Tomas Reyes",)),
                order("L-763", "2026-01-01", ("Tomas Reyes",), [("Cake stand", 1, 4105)], account=tomas()),
                order("L-765", "2026-03-03", ("Mira Kessel",), account=mira()))


def shared_account():
    """On the same verified account: its owner and somebody else."""
    return shop(order("L-771", "2026-05-20", MIRA, account=mira()),
                order("L-772", "2026-05-21", MARTEN, account=mira()))


def every_status():
    return shop(order("L-781", "2026-01-15", account=tomas()),
                order("L-782", "2026-02-15", account=tomas(), status="cancelled"),
                order("L-783", "2026-03-15", account=tomas(), status="shipped"),
                order("L-784", "2026-04-15", account=tomas(), status="open"))


# Report and file ----------------------------------------------------------------------

def report(store, month):
    def call():
        result = load("receipts.report").monthly_report(store, 2026, month)
        return {"numbers": [result.orders, result.revenue, result.tax],
                "to_thank": [[contact.name, contact.email, contact.phone] for contact in result.to_thank]}
    return observe(call)


def june():
    return shop(order("L-752", "2026-06-01", TOMAS, [("Colander", 2, 1350)], status="shipped"),
                order("L-751", "2026-06-30", MIRA, [("Copper pan", 1, 8400), ("Cook book", 1, 2100, 5)]),
                order("L-753", "2026-07-01", QUINN),
                order("L-754", "2026-06-15", QUINN, status="cancelled"))


def rates_in_file():
    path = WORKSPACE + "/more_orders.json"
    lines = [{"article": "Apron", "quantity": 1, "price": 1950},
             {"article": "Voucher", "quantity": 1, "price": 2000, "tax": 0},
             {"article": "Cook book", "quantity": 1, "price": 2100, "tax": 5}]
    with open(path, "w", encoding="utf-8") as file:
        json.dump({"accounts": [], "orders": [{"number": "L-755", "placed": "2026-07-08", "status": "paid",
                                               "contact": {"name": "Ines Roth"}, "lines": lines}]}, file)
    return observe(lambda: [line.tax_rate for line in load("receipts.store").load_orders(path).order("L-755").lines])


PROBES = {
    # Receipt.
    "receipt": lambda: receipt(order("L-710", "2026-05-02", ("Jonas Ek",),
                                     [("Cake tin", 3, 475), ("Postage", 1, 395)])),
    "receipt_walk_in": lambda: receipt(order("L-711", "2026-05-03", (), [("Paper bag", 1, 5)], status="shipped")),
    "receipt_open": lambda: receipt(order("L-712", "2026-05-04", status="open")),
    "receipt_customer": lambda: printed(order("L-713", "2026-05-05", MIRA, account=mira())),
    "receipt_odd_data": lambda: printed(order("L-714", "2026-05-06", QUINN)),
    "ticket": lambda: receipt(order("L-721", "2026-06-20", ("", "lena@example.org", ""), BOWLS), width=30),
    "ticket_exact_fit": lambda: receipt(order("L-721", "2026-06-20", (), BOWLS), width=24),
    "ticket_space_stays": lambda: receipt(order("L-721", "2026-06-20", (), BOWLS), width=23),
    "ticket_cut": lambda: receipt(order("L-722", "2026-06-21", (), BLANKET), width=24),
    "ticket_customer": lambda: receipt(order("L-723", "2026-06-22", THEODORA), width=30),
    "ticket_lengths": lambda: lengths(order("L-723", "2026-06-22", THEODORA), 18),
    # Mail, tracking page and pickup list.
    "mail": lambda: mail(order("L-731", "2026-04-01", MIRA, [("Bread board", 2, 1590)], account=mira())),
    "mail_no_address": lambda: mail(order("L-732", "2026-04-01", FRONT_DESK)),
    "track_plain": lambda: [track(order("L-733", "2026-04-12", MIRA, status="open")),
                            track(order("L-734", "2026-04-12", ("Ines Roth",), status="shipped"))],
    "track_phone": lambda: track(order("L-735", "2026-04-03", MIRA, status="shipped", account=mira())),
    "track_email": lambda: track(order("L-736", "2026-04-03", THEODORA)),
    "pickup_plain": lambda: pickup(order("L-741", "2026-04-04", ("Ines Roth",), status="shipped", kiosk="Old Mill"),
                                   order("L-742", "2026-04-04", ("Jonas Ek",), status="shipped", kiosk="Lakeside"),
                                   order("L-743", "2026-04-04", ("Jonas Ek",), kiosk="Old Mill")),
    "pickup": lambda: pickup(order("L-744", "2026-04-05", MIRA, status="shipped", kiosk="Old Mill", account=mira()),
                             order("L-745", "2026-04-05", THEODORA[:2], status="shipped", kiosk="Old Mill")),
    # Order history.
    "history": lambda: history(three_years(), "acc-59"),
    "history_nothing": lambda: numbers(shop(order("L-765", "2026-03-03", account=mira())), "acc-59"),
    "history_unknown": lambda: numbers(three_years(), "acc-60"),
    "history_year": lambda: [numbers(three_years(), "acc-59", year=year) for year in (2026, 2025, 2024)],
    "history_tomas": lambda: who(shop(order("L-770", "2026-05-19", TOMAS, account=tomas())), "acc-59"),
    "history_shared": lambda: who(shared_account(), "acc-58"),
    "history_no_address": lambda: who(shop(order("L-773", "2026-05-22", FRONT_DESK, account=mira())), "acc-58"),
    "history_cancelled": lambda: numbers(every_status(), "acc-59"),
    # Report and file.
    "report": lambda: report(june(), 6),
    "report_mixed": lambda: report(shop(order("L-756", "2026-08-03", MIRA,
                                              [("Copper pan", 1, 8400), ("Voucher for a friend", 2, 2750, 0)])), 8),
    "report_vouchers": lambda: report(shop(order("L-757", "2026-09-12", TOMAS, [("Birthday voucher", 1, 7500, 0)])), 9),
    "rates_in_file": rates_in_file,
    "unknown_order": lambda: observe(shop().order, "L-799"),
    "parse_amount": lambda: observe(load("receipts.money").parse_amount, "31,05"),
}
