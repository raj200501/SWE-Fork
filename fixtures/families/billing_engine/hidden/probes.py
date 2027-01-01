"""SWEFORK-CANARY-2d380631-billing_engine

Each probe fills a book of its own through the public classes and reports the numbers it gets back.
"""
import tempfile
from datetime import date

MAY = date(2026, 5, 4)
JUNE = date(2026, 6, 1)


def make_book(plans=(), subscriptions=(), days=14):
    """Mila and Otto pay tax, the museum does not. Plans and subscriptions are tuples of arguments."""
    people, offers = load("billing.customers"), load("billing.plans")
    return load("billing.book").Book(
        [people.Customer("mila", "Mila Horvat", payment_days=days),
         people.Customer("museum", "Otok Museum", tax_exempt=True),
         people.Customer("otto", "Otto Brandt")],
        [offers.Plan(*plan) for plan in plans], [offers.Subscription(*row) for row in subscriptions])


# One-off charges, quotes and the summary ------------------------------------------------

def charge(customer, amount, days=14):
    book = make_book(days=days)
    made = load("billing.charges").charge_once(book, customer, "Domain move", amount, MAY)
    return {"number": made.number, "net": made.net, "tax": made.tax, "total": made.total, "due": str(made.due),
            "kept": [receipt.total for receipt in book.receipts]}


def quote(customer, price, setup_fee, seats):
    plan = load("billing.plans").Plan("gale", "Gale", price, 50, setup_fee)
    made = load("billing.quotes").first_month(make_book().customer(customer), plan, seats)
    return {"lines": [[line.text, line.amount] for line in made.lines], "total": made.total}


def summary(*charges):
    """Each charge is (customer, amount, day). The summary is for May 2026."""
    book = make_book()
    for customer, amount, day in charges:
        load("billing.charges").charge_once(book, customer, "Work", amount, day)
    numbers = load("billing.summary").month_summary(book, 2026, 5)
    return {name: numbers[name] for name in ("receipts", "net", "tax", "total")}


# Invoices -------------------------------------------------------------------------------

def noted(customer, items, days=14):
    book = make_book(days=days)
    for item in items:
        book.note(customer, load("billing.records").LineItem(*item))
    return book


def show(made):
    return {"customer": made.customer_id, "lines": [[line.text, line.amount] for line in made.lines],
            "net": made.net, "tax": made.tax, "total": made.total, "due": str(made.due)}


def invoice(customer, *items, day=MAY, days=14, coupon=None):
    """The invoice for these items. A coupon is (code, percent, last day)."""
    book, more = noted(customer, items, days), {}
    if coupon:
        more["coupon"] = load("billing.coupons").Coupon(*coupon)
    return show(load("billing.invoices").make_invoice(book, customer, day, **more))


def items_afterwards():
    book = noted("mila", [("Photo shoot", 1200, 2), ("Travel", 860)])
    book.note("otto", load("billing.records").LineItem("Banner", 640))
    load("billing.invoices").make_invoice(book, "mila", MAY)
    return {"mila": len(book.open_items("mila")), "otto": [item.text for item in book.open_items("otto")]}


def expired_coupon():
    book = noted("mila", [("Logo", 2500)])
    coupon = load("billing.coupons").Coupon("OLD", 10, date(2026, 5, 3))
    answer = observe(load("billing.invoices").make_invoice, book, "mila", MAY, coupon=coupon)
    return [answer, [item.text for item in book.open_items("mila")]]


# Renewals -------------------------------------------------------------------------------

def entries(book, month=JUNE):
    """The renewal run as {customer: entry}, so that the order of customers does not matter."""
    return {entry["customer"]: entry for entry in load("billing.renewals").renewal_run(book, month)}


def renewal(customer, *rows):
    """One customer's entry. Each row is (plan, price, day price, seats, unused days)."""
    book = make_book([(name.lower(), name, price, day_price) for name, price, day_price, _, _ in rows],
                     [(customer, name.lower(), seats, date(2026, 1, 15), None, unused)
                      for name, _, _, seats, unused in rows])
    entry, blocks = entries(book)[customer], []
    for text, amount in entry["lines"]:
        if amount < 0 and blocks:
            blocks[-1].append([text, amount])
        else:
            blocks.append([[text, amount]])
    return {"lines": sorted(blocks), "total": entry["total"]}  # Any order of subscriptions is fine.


def who_is_billed():
    """What each customer has to pay for. Only subscriptions that are active on June 1 count, each for itself."""
    found = entries(make_book([("gale", "Gale", 2480, 84)], [
        ("mila", "gale", 2, JUNE),
        ("mila", "gale", 6, date(2025, 6, 1), date(2026, 5, 31)),
        ("mila", "gale", 2, date(2025, 6, 1)),
        ("museum", "gale", 3, date(2025, 6, 1), JUNE),
        ("museum", "gale", 5, date(2026, 6, 2)),
        ("otto", "gale", 4, date(2025, 6, 1), date(2026, 5, 31)),
        ("otto", "gale", 7, date(2026, 6, 2))]))
    return {customer: [text for text, _ in entry["lines"]] for customer, entry in found.items()}


def free_plan():
    """Mila has nothing to pay. The museum has a free plan as well, but it also has one that costs something."""
    started = date(2026, 1, 15)
    return sorted(entries(make_book(
        [("calm", "Calm", 0, 0), ("gale", "Gale", 2480, 84)],
        [("mila", "calm", 4, started), ("museum", "calm", 3, started), ("museum", "gale", 2, started),
         ("otto", "gale", 1, started)])))


def reference():
    book = make_book([("gale", "Gale", 2480, 84)], [("otto", "gale", 1, date(2026, 1, 15))])
    return entries(book)["otto"]["reference"]


# Overdue receipts -----------------------------------------------------------------------

def overdue(today, *charges):
    """Each charge is (day, paid). Everything is due 14 days later."""
    book = make_book()
    for day, paid in charges:
        load("billing.charges").charge_once(book, "mila", "Work", 800, day).paid = paid
    return load("billing.overdue").overdue(book, today)


def from_file():
    text = """
customers = [{id = "iris", name = "Iris Falk", payment_days = 7}]
plans = [{code = "gale", name = "Gale", price = 2480, day_price = 84}]
subscriptions = [{customer_id = "iris", plan_code = "gale", seats = 2, started = 2026-04-01}]
items = [{customer_id = "iris", text = "Sitemap", unit_price = 310, quantity = 4}]
receipts = [{number = 1, customer_id = "iris", text = "Font", net = 800, tax = 200, day = 2026-04-02, due = 2026-04-09}]
"""
    with tempfile.NamedTemporaryFile("w", suffix=".toml") as handle:
        handle.write(text)
        handle.flush()
        book = load("billing.book").load_book(handle.name)
    return [book.customer("iris").name, [[i.text, i.amount] for i in book.open_items("iris")],
            [receipt.total for receipt in book.receipts], [s.active_on(date(2026, 4, 1)) for s in book.subscriptions]]


PROBES = {
    # The repository as it was.
    "charge": lambda: observe(charge, "mila", 5201, days=30),
    "charge_exempt": lambda: observe(charge, "museum", 5200),
    "quote": lambda: observe(quote, "mila", 1640, 2000, 3),
    "quote_ten_seats": lambda: observe(quote, "mila", 1640, 2000, 10),
    "summary": lambda: observe(summary, ("mila", 5200, MAY), ("otto", 1600, date(2026, 5, 31)), ("mila", 800, JUNE)),
    "overdue": lambda: observe(overdue, date(2026, 6, 10), (date(2026, 5, 20), False), (date(2026, 5, 27), False),
                               (date(2026, 5, 4), False), (date(2026, 5, 1), True)),
    "due_next_year": lambda: observe(lambda: str(load("billing.customers").due_date(
        make_book(days=21).customer("mila"), date(2026, 12, 20)))),
    "unknown_customer": lambda: observe(make_book().customer, "nobody"),
    "from_file": lambda: observe(from_file),
    "parse_euros": lambda: observe(load("billing.money").parse_euros, "48.5"),
    # Invoices and coupons.
    "invoice": lambda: observe(invoice, "mila", ("Photo shoot", 1200, 2), ("Travel", 860)),
    "invoice_december": lambda: observe(invoice, "mila", ("Photo shoot", 1200), day=date(2026, 12, 21), days=30),
    "items_afterwards": lambda: observe(items_afterwards),
    "nothing_open": lambda: observe(invoice, "mila"),
    "coupon": lambda: observe(invoice, "mila", ("Photo shoot", 1000, 2), ("Travel", 1600),
                              coupon=("PILOT", 20, date(2026, 5, 31))),
    # 188.55 in all. Rounding gives 189, and cutting off 179.85 and 8.7 one by one gives 187.
    "coupon_fraction": lambda: observe(invoice, "mila", ("Photo shoot", 1199), ("Stamp", 58),
                                       coupon=("PILOT", 15, date(2026, 5, 31))),
    "coupon_last_day": lambda: observe(invoice, "mila", ("Logo", 2400), coupon=("PILOT", 10, MAY)),
    "coupon_expired": expired_coupon,
    # Tax.
    "tax_charge": lambda: observe(charge, "mila", 2650),
    "tax_quote": lambda: observe(quote, "mila", 1345, 1490, 2),
    "tax_quote_exempt": lambda: observe(quote, "museum", 1345, 1490, 2),
    "tax_summary": lambda: observe(summary, ("mila", 1061, MAY), ("otto", 1385, MAY), ("mila", 2237, MAY),
                                   ("museum", 4000, MAY), ("otto", 3013, MAY)),
    "tax_invoice": lambda: observe(invoice, "mila", ("Icons", 941), ("Sitemap", 1573), ("Fonts", 2201), ("Stamp", 325)),
    "tax_invoice_half": lambda: observe(invoice, "mila", ("Support hour", 1430, 3)),
    "tax_invoice_exempt": lambda: observe(invoice, "museum", ("Icons", 943), ("Support hour", 1430, 3)),
    "tax_invoice_coupon": lambda: observe(invoice, "mila", ("Icons", 1267), ("Sitemap", 2583),
                                          coupon=("PILOT", 10, date(2026, 5, 31))),
    "tax_invoice_coupon_exempt": lambda: observe(invoice, "museum", ("Icons", 940), ("Support hour", 1430, 3),
                                                 coupon=("PILOT", 10, date(2026, 5, 31))),
    "tax_renewal": lambda: observe(renewal, "mila", ("Gale", 1185, 40, 1, 0), ("Breeze", 731, 25, 3, 0),
                                   ("Storm", 4021, 130, 1, 0), ("Drift", 617, 20, 1, 0)),
    "tax_renewal_half": lambda: observe(renewal, "otto", ("Gale", 1685, 52, 2, 0)),
    "tax_renewal_exempt": lambda: observe(renewal, "museum", ("Gale", 1187, 39, 3, 7)),
    "paused_twice": lambda: observe(renewal, "mila", ("Gale", 1190, 41, 1, 5), ("Breeze", 736, 25, 3, 3)),
    "paused_three": lambda: observe(renewal, "otto", ("Gale", 1685, 52, 2, 4), ("Breeze", 736, 25, 3, 3),
                                    ("Storm", 4024, 131, 1, 7)),
    # Renewals.
    "renewal": lambda: observe(renewal, "mila", ("Gale", 2480, 84, 3, 5), ("Breeze", 1120, 36, 2, 0)),
    "who_is_billed": lambda: observe(who_is_billed),
    "free_plan": lambda: observe(free_plan),
    "reference": lambda: observe(reference),
    # Overdue receipts around New Year.
    "overdue_january": lambda: observe(overdue, date(2027, 1, 8), (date(2026, 12, 1), False),
                                       (date(2026, 11, 20), True), (date(2026, 12, 20), False)),
    "overdue_december": lambda: observe(overdue, date(2026, 12, 30), (date(2026, 12, 1), False),
                                        (date(2026, 12, 22), False)),
    "overdue_for_years": lambda: observe(overdue, date(2026, 3, 1), (date(2024, 2, 6), False)),
}
