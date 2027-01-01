"""Prices. All amounts are Decimal, in euros."""
from decimal import ROUND_HALF_UP, Decimal

from shop.models import Product


def cents(amount: Decimal) -> Decimal:
    """Round to whole cents. Half a cent goes up, so that no cart ends up a cent short."""
    return amount.quantize(Decimal("0.01"), ROUND_HALF_UP)


def price_now(product: Product) -> Decimal:
    """What one piece costs, with the sale taken off."""
    return cents(product.price * (100 - product.sale) / 100)
