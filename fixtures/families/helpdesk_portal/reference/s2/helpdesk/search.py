"""The search box on the customer's start page."""
from __future__ import annotations

from helpdesk.store import Store


def search_tickets(store: Store, customer_id: str, words: str) -> list[int]:
    """Ids of the customer's tickets that mention the words, lowest id first."""
    wanted = words.casefold()
    found = []
    for ticket in store.tickets_of(customer_id):
        texts = [ticket.subject] + [message.body for message in ticket.public_messages]
        if any(wanted in text.casefold() for text in texts):
            found.append(ticket.id)
    return sorted(found)
