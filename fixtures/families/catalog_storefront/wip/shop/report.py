"""Numbers for ourselves. The website does not use them."""
from collections import Counter

from shop.catalog import Catalog
from shop.models import Order


def pieces_sold(orders: list[Order]) -> Counter[str]:
    """How many pieces of each SKU people have ordered."""
    sold: Counter[str] = Counter()
    for order in orders:
        sold.update(order.pieces)
    return sold


def stock_report(catalog: Catalog, orders: list[Order]) -> list[tuple[str, int, int]]:
    """SKU, stock and pieces sold for every product. The lowest stock comes first."""
    sold = pieces_sold(orders)
    rows = [(product.sku, product.stock, sold[product.sku]) for product in catalog.products()]
    return sorted(rows, key=lambda row: row[1])


def to_reorder(catalog: Catalog, orders: list[Order]) -> list[str]:
    """SKUs of which we have fewer than people have ordered. TODO: group them by supplier."""
    sold = pieces_sold(orders)
    return [product.sku for product in catalog.products() if product.stock < sold[product.sku]]
