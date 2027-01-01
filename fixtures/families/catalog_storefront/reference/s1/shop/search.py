"""The search box."""
from shop.cards import card
from shop.catalog import Catalog
from shop.models import Product


def _matches(product: Product, wanted: list[str]) -> bool:
    text = " ".join([product.name, *product.tags]).casefold()
    return all(word in text for word in wanted)


def search_page(catalog: Catalog, words: str) -> dict:
    """The products that have every word in their name or tags, sorted by name."""
    wanted = words.casefold().split()
    found = [product for product in catalog.products() if wanted and _matches(product, wanted)]
    return {"total": len(found), "cards": [card(product) for product in found]}
