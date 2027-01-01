"""Recommendations under a product."""
from collections import Counter

from shop.cards import card
from shop.catalog import Catalog
from shop.models import Order, Product
from shop.money import price_now


def _card(product: Product) -> dict:
    return card(product) if product.stock > 0 else card(product) | {"badge": "Sold out"}


def also_bought(catalog: Catalog, orders: list[Order], sku: str, limit: int = 4) -> list[dict]:
    """What people bought together with a product: most shared orders first, then the cheaper one.

    Only here we also show sold-out products, with a badge, if there is a date for the next delivery.
    """
    together: Counter[str] = Counter()
    for order in orders:
        if sku in order.pieces:
            together.update(other for other in order.pieces if other != sku)
    others = [product for product in catalog.products()
              if product.sku in together and (product.stock > 0 or product.restock_on)]
    others.sort(key=lambda product: (-together[product.sku], price_now(product)))
    return [_card(product) | {"together": together[product.sku]} for product in others[:limit]]
