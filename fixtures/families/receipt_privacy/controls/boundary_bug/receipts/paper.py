"""The paper receipt for the counter and for ticket printers with short lines."""
from receipts.errors import NotPaid
from receipts.models import Order
from receipts.money import amount
from receipts.privacy import outside_contact


def receipt_lines(order: Order, width: int | None = None) -> list[str]:
    """What gets printed, from top to bottom. ``width`` is the line length of a ticket printer."""
    if order.status == "open":
        raise NotPaid(order.number)
    contact = outside_contact(order)
    priced = [(f"{line.quantity} x {line.article}", amount(line.total)) for line in order.lines]
    priced.append(("Total", amount(order.total)))
    if width is None:
        return [
            f"Receipt {order.number}",
            order.placed.isoformat(),
            *(f"{text}  {price}" for text, price in priced),
            *(text for text in (contact.name, contact.email, contact.phone) if text),
        ]
    pairs = [(order.number, order.placed.isoformat()), *priced]
    if contact.name or contact.phone:
        pairs.append((contact.name, contact.phone))
    return [_spread(left, right, width) for left, right in pairs]


def _spread(left: str, right: str, width: int) -> str:
    """Both parts on one line of ``width`` characters. If it gets too long, the left part is cut."""
    if len(left) + len(right) > width:
        left = left[:width - len(right) - 1]
    return left.ljust(width - len(right)) + right
