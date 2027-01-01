"""The order history on the account page."""
from receipts.models import Contact, Order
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
         "contact": _contact(order)}
        for order in sorted(own, key=lambda order: order.placed, reverse=True)
    ]


def _contact(order: Order) -> Contact:
    """In full for the owner of a verified account, and only for orders with the owner's address."""
    account = order.account
    if account and account.verified and order.contact.email == account.email:
        return order.contact
    return outside_contact(order)
