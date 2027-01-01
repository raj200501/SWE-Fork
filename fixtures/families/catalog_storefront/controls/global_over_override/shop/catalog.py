"""All our products, in memory."""
from collections.abc import Iterable

from shop.models import Product


class UnknownProduct(LookupError):
    """There is no product with this SKU."""


class Catalog:
    def __init__(self, products: Iterable[Product] = ()) -> None:
        self._by_sku: dict[str, Product] = {}
        for product in products:
            self.add(product)

    def add(self, product: Product) -> None:
        """Add a product. It replaces an older entry with the same SKU."""
        self._by_sku[product.sku] = product

    def product(self, sku: str) -> Product:
        if sku not in self._by_sku:
            raise UnknownProduct(sku)
        return self._by_sku[sku]

    def products(self) -> list[Product]:
        """All products, sorted by name."""
        return sorted(self._by_sku.values(), key=lambda product: product.name)

    def listed(self) -> list[Product]:
        """The products that shoppers may see in a list: what we have, and what we will have again."""
        return [product for product in self.products() if product.stock > 0 or product.restock_on]
