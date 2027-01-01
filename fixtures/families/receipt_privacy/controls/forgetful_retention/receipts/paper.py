"""The paper receipt, in the normal layout and for ticket printers."""
from receipts.errors import NotPaid
from receipts.models import Order
from receipts.money import amount


def receipt_lines(order: Order, width: int | None = None) -> list[str]:
    """What gets printed, from top to bottom. ``width`` is the line length of a ticket printer."""
    if order.status == "open":
        raise NotPaid(order.number)
    return _normal(order) if width is None else _ticket(order, width)


def _normal(order: Order) -> list[str]:
    lines = [f"Receipt {order.number}", order.placed.isoformat()]
    for line in order.lines:
        lines.append(f"{line.quantity} x {line.article}  {amount(line.total)}")
    lines.append(f"Total  {amount(order.total)}")
    lines += filter(None, [order.contact.name, order.contact.email, order.contact.phone])
    return lines


def _ticket(order: Order, width: int) -> list[str]:
    def row(left: str, right: str) -> str:
        return left[:width - len(right) - 1].ljust(width - len(right)) + right

    lines = [row(order.number, order.placed.isoformat())]
    for line in order.lines:
        lines.append(row(f"{line.quantity} x {line.article}", amount(line.total)))
    lines.append(row("Total", amount(order.total)))
    if order.contact.name or order.contact.phone:
        lines.append(row(order.contact.name, order.contact.phone))
    return lines
