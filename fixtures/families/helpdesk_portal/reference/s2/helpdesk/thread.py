"""One ticket with its whole conversation."""
from __future__ import annotations

from helpdesk.store import Store


def render_thread(store: Store, ticket_id: int) -> str:
    ticket = store.ticket(ticket_id)
    lines = [f"#{ticket.id} {ticket.subject}"]
    lines += [f"{message.author}: {message.body}" for message in ticket.public_messages]
    return "\n".join(lines)
