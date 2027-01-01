"""The order history on the account page."""
from receipts.money import amount
from receipts.privacy import outside_contact
from receipts.store import OrderStore


def order_history(store: OrderStore, account_id: str, year: int | None = None) -> list[dict[str, object]]:
    """The orders of an account, newest first. Cancelled ones are left out."""
    account = store.account(account_id)
    own = [order for order in store if order.account == account and order.status != "cancelled"]
    if year is not None:
        own = [order for order in own if order.placed.year == year]
    return [
        {"number": order.number, "placed": order.placed.isoformat(), "total": amount(order.total),
         "contact": outside_contact(order)}
        for order in sorted(own, key=lambda order: order.placed, reverse=True)
    ]
