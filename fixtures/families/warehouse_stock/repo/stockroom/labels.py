"""Labels to print and stick on."""
from stockroom.items import Item


def shelf_label(item: Item, shelf: str) -> str:
    """The shelf, and below it what lies there."""
    return f"{shelf}\n{item.name} [{item.sku}]"
