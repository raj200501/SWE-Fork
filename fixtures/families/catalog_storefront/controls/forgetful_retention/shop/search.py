"""The search box."""
import math

from shop.cards import card
from shop.catalog import Catalog, UnknownProduct
from shop.models import Product


def _matches(product: Product, wanted: list[str]) -> bool:
    text = " ".join([product.name, *product.tags]).casefold()
    return all(word in text for word in wanted)


def _find(catalog: Catalog, words: str) -> list[Product]:
    """The product with this article number, or else all that have every word in their name or tags."""
    try:
        return [catalog.product(words.strip().upper())]
    except UnknownProduct:
        wanted = words.casefold().split()
        return [product for product in catalog.products() if wanted and _matches(product, wanted)]


def search_page(catalog: Catalog, words: str, page: int = 1, per_page: int = 12) -> dict:
    """One page of what we have found, sorted by name. There is always a first page."""
    found = _find(catalog, words)
    pages = max(1, math.ceil(len(found) / per_page))
    if not 1 <= page <= pages:
        raise ValueError(f"page {page} does not exist, there are {pages}")
    first = (page - 1) * per_page
    return {
        "total": len(found),
        "pages": pages,
        "cards": [card(product) for product in found[first : first + per_page]],
    }
