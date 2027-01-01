"""The paper receipt for the counter."""
from receipts.errors import NotPaid
from receipts.models import Order
from receipts.money import amount


def receipt_lines(order: Order) -> list[str]:
    """What gets printed, from top to bottom."""
    if order.status == "open":
        raise NotPaid(order.number)
    contact = order.contact
    return [
        f"Receipt {order.number}",
        order.placed.isoformat(),
        *(f"{line.quantity} x {line.article}  {amount(line.total)}" for line in order.lines),
        f"Total  {amount(order.total)}",
        *(text for text in (contact.name, contact.email, contact.phone) if text),
    ]
