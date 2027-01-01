"""One word about an item, for the page where customers order."""
from stockroom.warehouse import Warehouse


def stock_status(warehouse: Warehouse, sku: str) -> str:
    """``out`` if there is nothing, ``low`` if there is less than the minimum, otherwise ``ok``."""
    units = warehouse.on_hand(sku)
    if units == 0:
        return "out"
    return "low" if units < warehouse.item(sku).minimum else "ok"
