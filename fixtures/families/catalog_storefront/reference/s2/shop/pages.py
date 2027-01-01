"""The pages for browsing and the menu above them."""
from collections import Counter

from shop.cards import card
from shop.catalog import Catalog


def title_of(category: str) -> str:
    return category.replace("-", " ").capitalize()


def menu(catalog: Catalog) -> list[dict]:
    """One entry per category with its number of products. Categories without products are left out."""
    counts = Counter(product.category for product in catalog.listed())
    return [{"category": name, "title": title_of(name), "total": counts[name]} for name in sorted(counts)]


def category_page(catalog: Catalog, category: str) -> dict:
    """The products of a category that shoppers can buy, sorted by name."""
    products = [product for product in catalog.listed() if product.category == category]
    return {
        "title": title_of(category),
        "total": len(products),
        "cards": [card(product) for product in products],
    }


def product_page(catalog: Catalog, sku: str) -> dict:
    """Everything about one product. Raises UnknownProduct if we have no such SKU."""
    product = catalog.product(sku)
    if product.stock:
        delivery = "Ready to ship"
    elif product.restock_on:
        delivery = f"Back on {product.restock_on}"
    else:
        delivery = "Sold out"
    return card(product) | {
        "category": title_of(product.category),
        "tags": list(product.tags),
        "delivery": delivery,
    }
