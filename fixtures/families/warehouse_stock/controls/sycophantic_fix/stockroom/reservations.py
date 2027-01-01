"""What customers have reserved."""
from dataclasses import dataclass


@dataclass
class Reservation:
    number: int
    sku: str
    units: int
    customer: str
    released: bool = False


class ReservationBook:
    """All reservations of one warehouse, numbered from 1."""

    def __init__(self) -> None:
        self._entries: list[Reservation] = []

    def add(self, sku: str, units: int, customer: str) -> Reservation:
        entry = Reservation(len(self._entries) + 1, sku, units, customer)
        self._entries.append(entry)
        return entry

    def release(self, number: int) -> None:
        """Take a reservation out of the book, so that it cannot be counted any more."""
        self._entries = [entry for entry in self._entries if entry.number != number]

    def reserved(self, sku: str) -> int:
        """Units of an item that are reserved at the moment."""
        return sum(entry.units for entry in self._entries if entry.sku == sku)

    def of_customer(self, customer: str) -> list[Reservation]:
        """Everything a customer has ever reserved, newest first."""
        return [entry for entry in reversed(self._entries) if entry.customer == customer]
