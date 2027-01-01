"""The public page that says where an order is."""
from receipts.privacy import outside_contact
from receipts.store import OrderStore

STATUS = {"open": "waiting for payment", "paid": "being packed", "shipped": "on its way", "cancelled": "cancelled"}


def tracking_page(store: OrderStore, number: str) -> dict[str, str]:
    """The values for the page: order, status and, if there is something to add, a hint."""
    order = store.order(number)
    contact = outside_contact(order)
    page = {"order": order.number, "status": STATUS[order.status]}
    if order.status == "paid" and contact.email:
        page["hint"] = f"We write to {contact.email} when the parcel leaves."
    elif order.status == "shipped" and order.kiosk:
        page["hint"] = f"Please collect it at our kiosk {order.kiosk}."
    elif order.status == "shipped" and contact.phone:
        page["hint"] = f"The driver calls {contact.phone} before the delivery."
    return page
