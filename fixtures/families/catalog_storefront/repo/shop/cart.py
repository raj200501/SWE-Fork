"""The shopping cart."""
from decimal import Decimal
from typing import NamedTuple

from shop.catalog import Catalog
from shop.models import Product
from shop.money import price_now

NOTHING = Decimal("0.00")
PARCEL = Decimal("4.90")
FREE_FROM = Decimal("50.00")


class Totals(NamedTuple):
    goods: Decimal
    shipping: Decimal
    to_pay: Decimal


class Cart:
    def __init__(self, catalog: Catalog) -> None:
        self.catalog = catalog
        self._pieces: dict[str, int] = {}

    def add(self, sku: str, pieces: int = 1) -> None:
        """Put a product into the cart, or more pieces of one that is already in it."""
        if pieces < 1:
            raise ValueError("add at least one piece")
        self.catalog.product(sku)  # Raises UnknownProduct if we have no such SKU.
        self._pieces[sku] = self._pieces.get(sku, 0) + pieces

    def remove(self, sku: str) -> None:
        self._pieces.pop(sku, None)

    def lines(self) -> list[tuple[Product, int]]:
        """Products and pieces, in the order in which they were added."""
        return [(self.catalog.product(sku), pieces) for sku, pieces in self._pieces.items()]

    def shipping(self) -> Decimal:
        """An empty cart ships nothing. Otherwise a parcel costs PARCEL, or nothing from FREE_FROM on."""
        worth = sum(price_now(product) for product, _ in self.lines())
        return NOTHING if not self._pieces or worth >= FREE_FROM else PARCEL

    def totals(self) -> Totals:
        """What the shopper has to pay, and for what."""
        goods = sum((price_now(product) * pieces for product, pieces in self.lines()), NOTHING)
        shipping = self.shipping()
        return Totals(goods, shipping, goods + shipping)
