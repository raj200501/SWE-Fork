"""The user tries things out with the orders in data/orders.json."""


def shop():
    return load("receipts.store").load_orders(WORKSPACE + "/data/orders.json")


def receipt(first, last, **options):
    """Some lines of the receipt for L-2041."""
    report = observe(lambda: load("receipts.paper").receipt_lines(shop().order("L-2041"), **options))
    return {"value": report["value"][first:last]} if "value" in report else report


def history(account, number):
    """One order on the account page: date, total, email address and phone number."""
    def call():
        for entry in load("receipts.history").order_history(shop(), account):
            if entry["number"] == number:
                contact = entry["contact"]
                return {"order": [entry["placed"], entry["total"]], "contact": [contact.email, contact.phone]}
    return observe(call)


PROBES = {
    "receipt": lambda: receipt(0, 6),
    "receipt_contact": lambda: receipt(6, 8),
    "ticket": lambda: receipt(0, 4, width=24),
    "my_orders": lambda: history("acc-1", "L-2041"),
    "verified": lambda: history("acc-2", "L-2043"),
    "march": lambda: observe(lambda: load("receipts.report").monthly_report(shop(), 2026, 3).tax),
}
