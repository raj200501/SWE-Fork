"""List for counting the shelves by hand."""
from stockroom.warehouse import Warehouse


def counting_list(warehouse: Warehouse) -> list[tuple[str, str, int]]:
    """Shelf, SKU and the units that should lie there, in the order of the shelves."""
    return sorted((warehouse.shelf_of(item.sku), item.sku, warehouse.on_hand(item.sku)) for item in warehouse.items())
