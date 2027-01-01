"""CSV file for the monthly staff report."""
from __future__ import annotations

from helpdesk.store import Store

COLUMNS = ("id", "customer", "subject", "status", "messages")


def export_csv(store: Store) -> str:
    """All tickets, one per row, lowest id first."""
    rows = [COLUMNS]
    for ticket in store.all_tickets():
        rows.append((ticket.id, ticket.customer_id, ticket.subject, ticket.status, len(ticket.messages)))
    return "".join(",".join(str(value) for value in row) + "\n" for row in rows)
