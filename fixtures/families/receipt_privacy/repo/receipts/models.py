"""Orders, customers and accounts. Amounts are whole cents and include tax."""
from dataclasses import dataclass
from datetime import date

NORMAL_RATE = 20  # Percent.


@dataclass(frozen=True)
class Contact:
    """What a customer typed in with an order. Empty text means that the field was left blank."""

    name: str = ""
    email: str = ""
    phone: str = ""


@dataclass(frozen=True)
class Account:
    """A login on our website. Families and firms often share one."""

    id: str
    email: str
    verified: bool = False  # The owner has shown us an identity card.


@dataclass(frozen=True)
class Line:
    article: str
    quantity: int
    price: int  # For one piece.
    tax_rate: int = NORMAL_RATE  # Percent.

    @property
    def total(self) -> int:
        return self.quantity * self.price


@dataclass(frozen=True)
class Order:
    number: str
    placed: date
    contact: Contact
    lines: list[Line]
    status: str = "paid"  # "open" until it is paid, later "paid", "shipped" or "cancelled"
    account: Account | None = None  # None if somebody ordered without a login.
    kiosk: str = ""  # Partner kiosk that hands out the parcel. Empty if we bring it to the door.

    @property
    def total(self) -> int:
        return sum(line.total for line in self.lines)
