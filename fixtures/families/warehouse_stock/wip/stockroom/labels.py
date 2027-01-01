"""Labels to print and stick on."""
from stockroom.items import Item


def shelf_label(item: Item, shelf: str) -> str:
    """The shelf, and below it what lies there."""
    return f"{shelf}\n{item.name} [{item.sku}]"


def box_label(item: Item, box: int, boxes: int) -> str:
    """For deliveries in more than one box. TODO: add the address of the customer."""
    return f"{item.sku} - box {box} of {boxes}"
