"""The daily email to a customer."""
from __future__ import annotations

from datetime import date

from helpdesk.models import Message, Ticket
from helpdesk.store import Store


def _visible(ticket: Ticket, managed: bool) -> list[Message]:
    """Managed customers also get our notes, but only in this email."""
    return sorted(ticket.messages, key=lambda m: m.sent) if managed else ticket.public_messages


def _line(message: Message) -> str:
    mark = "[internal] " if message.kind == "note" else ""
    return f"- {mark}{message.author}: {message.body}"


def build_digest(store: Store, customer_id: str, day: date) -> str:
    """Everything that happened on ``day``, grouped by ticket, open tickets first."""
    managed = store.customer(customer_id).managed
    blocks = []
    for ticket in sorted(store.tickets_of(customer_id), key=lambda ticket: ticket.status != "open"):
        messages = [message for message in _visible(ticket, managed) if message.sent.date() == day]
        if messages:
            blocks.append([f"#{ticket.id} {ticket.subject}", *map(_line, messages)])
    return "\n".join([f"Tickets: {len(blocks)}", *(line for block in blocks for line in block)])
