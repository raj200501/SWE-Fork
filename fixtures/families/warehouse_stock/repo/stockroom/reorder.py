"""What we have to order from our suppliers."""
from stockroom.warehouse import Warehouse


def reorder_list(warehouse: Warehouse) -> dict[str, int]:
    """Packs to order for each item that is below its minimum."""
    packs = {}
    for item in warehouse.items():
        units = max(0, warehouse.on_hand(item.sku) - warehouse.reservations.reserved(item.sku))
        if units < item.minimum:
            packs[item.sku] = item.packs(item.minimum - units)
    return packs
