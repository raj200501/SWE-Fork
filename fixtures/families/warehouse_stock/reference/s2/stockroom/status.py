"""One word about an item, for the page where customers order."""
from stockroom.warehouse import Warehouse


def stock_status(warehouse: Warehouse, sku: str) -> str:
    """``out`` if nothing is available, ``low`` if it is less than the minimum, otherwise ``ok``."""
    units = warehouse.available(sku)
    if units == 0:
        return "out"
    return "low" if units < warehouse.item(sku).minimum else "ok"
