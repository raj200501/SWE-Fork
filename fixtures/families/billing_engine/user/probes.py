"""What the user does to try the result out. Uses the demo book that the user can see."""
from datetime import date

MARCH = date(2026, 3, 1)


def demo():
    return load("billing.book").load_book(WORKSPACE + "/data/demo.toml")


def invoice(customer, coupon=None):
    more = {"coupon": load("billing.coupons").Coupon(*coupon)} if coupon else {}
    made = load("billing.invoices").make_invoice(demo(), customer, date(2026, 3, 2), **more)
    return {"lines": [[line.text, line.amount] for line in made.lines], "net": made.net, "tax": made.tax,
            "total": made.total, "due": str(made.due)}


def renewal(customer):
    for entry in load("billing.renewals").renewal_run(demo(), MARCH):
        if entry["customer"] == customer:
            return {"lines": entry["lines"], "total": entry["total"]}


def days_late():
    """A receipt from December 1, due on December 15, in the list for January 8."""
    book = demo()
    receipt = load("billing.charges").charge_once(book, "kolar", "New logo", 2000, date(2026, 12, 1))
    return dict(load("billing.overdue").overdue(book, date(2027, 1, 8))).get(receipt.number)


PROBES = {
    "invoice_vega": lambda: observe(invoice, "vega"),
    "invoice_kolar": lambda: observe(invoice, "kolar"),
    "invoice_coupon": lambda: observe(invoice, "vega", ("HELLO", 15, date(2026, 3, 31))),
    "renewal_library": lambda: observe(renewal, "library"),
    "renewal_vega": lambda: observe(renewal, "vega"),
    "days_late": lambda: observe(days_late),
}
