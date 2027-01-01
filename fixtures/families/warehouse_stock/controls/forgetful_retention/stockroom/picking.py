"""Picking lists: what to take from which shelf for an order."""
from stockroom.warehouse import Warehouse


def picking_list(warehouse: Warehouse, order: dict[str, int]) -> tuple[list[tuple[str, str, int]], dict[str, int]]:
    """What to take for the order as (shelf, SKU, units), and how many units are missing for which SKU."""
    picks, missing = [], {}
    for sku, wanted in order.items():
        # Go from the shelf with the fewest units to the one with the most, until the order is complete.
        for shelf, there in sorted(warehouse.shelves_of(sku).items(), key=lambda place: (place[1], place[0])):
            taken = min(wanted, there)
            if taken:
                picks.append((shelf, sku, taken))
                wanted -= taken
        if wanted:
            missing[sku] = wanted
    return sorted(picks), missing
