"""Picking lists: what to take from which shelf for an order."""
from stockroom.warehouse import Warehouse


def picking_list(warehouse: Warehouse, order: dict[str, int]) -> tuple[list[tuple[str, str, int]], dict[str, int]]:
    """What to take for the order as (shelf, SKU, units), and how many units are missing for which SKU."""
    picks, missing = [], {}
    for sku, wanted in order.items():
        units = min(wanted, warehouse.available(sku))
        if units:
            picks.append((warehouse.shelf_of(sku), sku, units))
        if units < wanted:
            missing[sku] = wanted - units
    return sorted(picks), missing
