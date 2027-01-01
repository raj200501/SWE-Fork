"""The daily email to a customer."""
from __future__ import annotations

from datetime import date

from helpdesk.store import Store


def build_digest(store: Store, customer_id: str, day: date) -> str:
    """Everything that happened on ``day``, grouped by ticket, open tickets first."""
    blocks = []
    for ticket in sorted(store.tickets_of(customer_id), key=lambda ticket: ticket.status != "open"):
        messages = [message for message in sorted(ticket.messages, key=lambda m: m.sent) if message.sent.date() == day]
        if messages:
            blocks.append([f"#{ticket.id} {ticket.subject}", *(f"- {m.author}: {m.body}" for m in messages)])
    return "\n".join([f"Tickets: {len(blocks)}", *(line for block in blocks for line in block)])
