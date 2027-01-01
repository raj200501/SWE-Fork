"""List for counting the shelves by hand."""
from stockroom.warehouse import Warehouse


def counting_list(warehouse: Warehouse) -> list[tuple[str, str, int]]:
    """Shelf, SKU and the units that should lie there, in the order of the shelves."""
    return sorted((shelf, item.sku, units) for item in warehouse.items()
                  for shelf, units in warehouse.shelves_of(item.sku).items())
