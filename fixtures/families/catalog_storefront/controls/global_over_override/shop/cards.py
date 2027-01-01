"""What a product looks like in a list."""
from shop.models import Product
from shop.money import cents, price_now


def card(product: Product) -> dict:
    """The fields for the template. ``was`` is the old price and only there during a sale."""
    fields = {"sku": product.sku, "name": product.name, "price": str(price_now(product))}
    if product.sale:
        fields["was"] = str(cents(product.price))
    if product.stock == 0:
        fields["badge"] = "Sold out"
    return fields
