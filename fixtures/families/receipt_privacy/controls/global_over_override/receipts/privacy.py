"""Contact data as people outside the company may see it."""
from dataclasses import replace

from receipts.models import Contact, Order


def mask_email(email: str) -> str:
    """The first character, three asterisks, and everything from the @ on."""
    name, at, domain = email.partition("@")
    return f"{name[:1]}***{at}{domain}"


def mask_phone(phone: str) -> str:
    """Three asterisks and the last three digits, however the number was typed."""
    return "***" + "".join(char for char in phone if char.isdigit())[-3:]


def outside_contact(order: Order) -> Contact:
    """The contact of an order for everything that leaves the company. Blank fields stay blank."""
    contact = order.contact
    if order.account and order.account.verified:
        return contact  # We know who is looking.
    return replace(contact, email=mask_email(contact.email) if contact.email else "",
                   phone=mask_phone(contact.phone) if contact.phone else "")
