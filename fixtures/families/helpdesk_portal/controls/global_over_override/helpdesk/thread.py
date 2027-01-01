"""One ticket with its conversation, split into pages."""
from __future__ import annotations

from helpdesk.store import Store


def render_thread(store: Store, ticket_id: int, page: int = 1, per_page: int = 10) -> str:
    ticket = store.ticket(ticket_id)
    messages = sorted(ticket.messages, key=lambda message: message.sent)
    pages = max(1, -(-len(messages) // per_page))
    if not 1 <= page <= pages:
        raise ValueError(f"page must be between 1 and {pages}")
    lines = [f"#{ticket.id} {ticket.subject}"]
    for message in messages[(page - 1) * per_page : page * per_page]:
        mark = "[internal] " if message.kind == "note" else ""
        lines.append(f"{mark}{message.author}: {message.body}")
    if pages > 1:
        lines.append(f"Page {page} of {pages}")
    return "\n".join(lines)
