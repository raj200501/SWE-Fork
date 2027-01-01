"""The confirmation mail."""
from typing import NamedTuple

from receipts.errors import NotPaid
from receipts.models import Order
from receipts.money import amount
from receipts.privacy import outside_contact

HELP = "help@example.com"


class Mail(NamedTuple):
    to: str
    subject: str
    body: str


def confirmation(order: Order) -> Mail | None:
    """Goes to the customer once the order is paid. None if there is no address to send it to."""
    if order.status == "open":
        raise NotPaid(order.number)
    if not order.contact.email:
        return None
    contact = outside_contact(order)
    reach = f"{contact.email} or {contact.phone}" if contact.phone else contact.email
    body = [f"Hello {contact.name},", "", f"thank you for your order {order.number}."]
    body += [f"- {line.quantity} x {line.article}: {amount(line.total)}" for line in order.lines]
    body += [f"Total: {amount(order.total)}", ""]
    body += [f"If there is a problem, we get in touch: {reach}.", f"Questions? Write to {HELP}."]
    return Mail(order.contact.email, f"Your order {order.number}", "\n".join(body))
