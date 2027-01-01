"""The order history on the account page."""
from receipts.money import amount
from receipts.privacy import outside_contact
from receipts.store import OrderStore


def order_history(store: OrderStore, account_id: str, year: int | None = None) -> list[dict[str, object]]:
    """All orders of an account, newest first."""
    account = store.account(account_id)
    own = [order for order in store if order.account == account and year in (None, order.placed.year)]
    return [
        {"number": order.number, "placed": order.placed.isoformat(), "total": amount(order.total),
         "contact": outside_contact(order)}
        for order in sorted(own, key=lambda order: order.placed, reverse=True)
    ]
