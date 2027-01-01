"""The morning list for our partner kiosks."""
from receipts.store import OrderStore


def pickup_rows(store: OrderStore, kiosk: str) -> list[tuple[str, str, str]]:
    """The parcels that are on their way to one kiosk.

    Each row has the order number, the name, and what the kiosk asks for before it hands out
    the parcel: the phone number or, if that was left blank, the email address.
    """
    return [(order.number, order.contact.name, order.contact.phone or order.contact.email)
            for order in store if order.kiosk == kiosk and order.status == "shipped"]
