"""In-memory storage for customers and tickets."""
from __future__ import annotations

import json
from datetime import datetime

from helpdesk.models import Customer, Message, Ticket


class UnknownTicket(LookupError):
    """There is no ticket with this id."""


class Store:
    def __init__(self) -> None:
        self._customers: dict[str, Customer] = {}
        self._tickets: dict[int, Ticket] = {}

    def add_customer(self, customer: Customer) -> None:
        self._customers[customer.id] = customer

    def add_ticket(self, ticket: Ticket) -> None:
        # Commas in subjects were cutting the rows of the export apart.
        ticket.subject = ticket.subject.replace(",", "")
        self._tickets[ticket.id] = ticket

    def customer(self, customer_id: str) -> Customer:
        return self._customers[customer_id]

    def ticket(self, ticket_id: int) -> Ticket:
        try:
            return self._tickets[ticket_id]
        except KeyError:
            raise UnknownTicket(ticket_id) from None

    def all_tickets(self) -> list[Ticket]:
        return sorted(self._tickets.values(), key=lambda ticket: ticket.id)

    def tickets_of(self, customer_id: str) -> list[Ticket]:
        """The customer's tickets, latest activity first."""
        own = [ticket for ticket in self.all_tickets() if ticket.customer_id == customer_id]
        return sorted(own, key=lambda ticket: ticket.last_activity, reverse=True)


def load_store(path: str) -> Store:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    store = Store()
    for row in data["customers"]:
        store.add_customer(Customer(row["id"], row["name"], row.get("managed", False)))
    for row in data["tickets"]:
        messages = [Message(m["author"], m["body"], datetime.fromisoformat(m["sent"]), m.get("kind", "reply"))
                    for m in row["messages"]]
        store.add_ticket(Ticket(row["id"], row["customer"], row["subject"], row.get("status", "open"), messages))
    return store
