"""Products and orders."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Product:
    sku: str  # Our article number, always in upper case.
    name: str
    category: str  # In lower case with dashes, for example "writing-paper".
    price: Decimal
    stock: int  # Pieces on the shelf.
    added: date
    sale: int = 0  # Percent off the price.
    restock_on: date | None = None  # Day of the next delivery, if we have one.
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class Order:
    number: int
    day: date
    pieces: dict[str, int]  # How many pieces of which SKU.
