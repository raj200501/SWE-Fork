"""The front page."""
from shop.cards import card
from shop.catalog import Catalog


def front_page(catalog: Catalog, places: int = 4) -> dict:
    """Two rows of cards with at most ``places`` each: new products and the best offers."""
    products = catalog.products()
    newest = sorted(products, key=lambda product: product.added, reverse=True)
    offers = sorted((p for p in products if p.sale), key=lambda product: product.sale, reverse=True)
    return {
        "new": [card(product) for product in newest[:places]],
        "offers": [card(product) for product in offers[:places]],
    }
