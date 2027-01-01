"""One ticket with its whole conversation."""
from __future__ import annotations

from helpdesk.store import Store


def render_thread(store: Store, ticket_id: int) -> str:
    ticket = store.ticket(ticket_id)
    lines = [f"#{ticket.id} {ticket.subject}"]
    for message in sorted(ticket.messages, key=lambda message: message.sent):
        lines.append(f"{message.author}: {message.body}")
    return "\n".join(lines)
