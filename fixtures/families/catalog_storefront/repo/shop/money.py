"""Prices. All amounts are Decimal, in euros."""
from decimal import ROUND_HALF_DOWN, Decimal

from shop.models import Product


def cents(amount: Decimal) -> Decimal:
    """Round to whole cents. Half a cent goes down, in the shopper's favour."""
    return amount.quantize(Decimal("0.01"), ROUND_HALF_DOWN)


def price_now(product: Product) -> Decimal:
    """What one piece costs, with the sale taken off."""
    return cents(product.price * (100 - product.sale) / 100)
