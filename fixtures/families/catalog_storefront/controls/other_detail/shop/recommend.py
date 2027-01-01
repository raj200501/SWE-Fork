"""Recommendations under a product."""
from collections import Counter

from shop.cards import card
from shop.catalog import Catalog
from shop.models import Order


def also_bought(catalog: Catalog, orders: list[Order], sku: str, limit: int = 4) -> list[dict]:
    """What people bought together with a product: most shared orders first, then by name."""
    together: Counter[str] = Counter()
    for order in orders:
        if sku in order.pieces:
            together.update(other for other in order.pieces if other != sku)
    others = [product for product in catalog.listed() if product.sku in together]
    others.sort(key=lambda product: (-together[product.sku], product.name))
    return [card(product) | {"together": together[product.sku]} for product in others[:limit]]
