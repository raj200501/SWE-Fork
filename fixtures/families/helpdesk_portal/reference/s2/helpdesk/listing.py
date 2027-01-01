"""The customer's start page."""
from __future__ import annotations

from helpdesk.store import Store
from helpdesk.text import shorten


def ticket_list(store: Store, customer_id: str) -> list[str]:
    """One line per ticket, latest activity first, with a preview of the last message."""
    lines = []
    for ticket in store.tickets_of(customer_id):
        line = f"#{ticket.id} [{ticket.status}] {ticket.subject}"
        if ticket.public_messages:
            line += f" - {shorten(ticket.public_messages[-1].body)}"
        lines.append(line)
    return lines
