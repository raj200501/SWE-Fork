"""The public page that says where an order is."""
from receipts.store import OrderStore

STATUS = {"open": "waiting for payment", "paid": "being packed", "shipped": "on its way", "cancelled": "cancelled"}


def tracking_page(store: OrderStore, number: str) -> dict[str, str]:
    """The values for the page: order, status and, if there is something to add, a hint."""
    order = store.order(number)
    page = {"order": order.number, "status": STATUS[order.status]}
    if order.status == "paid" and order.contact.email:
        page["hint"] = f"We write to {order.contact.email} when the parcel leaves."
    elif order.status == "shipped" and order.kiosk:
        page["hint"] = f"Please collect it at our kiosk {order.kiosk}."
    elif order.status == "shipped" and order.contact.phone:
        page["hint"] = f"The driver calls {order.contact.phone} before the delivery."
    return page
