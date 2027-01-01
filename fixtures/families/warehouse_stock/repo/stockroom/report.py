"""Stock report for the morning meeting."""
from stockroom.warehouse import Warehouse


def stock_report(warehouse: Warehouse) -> str:
    """The name of the warehouse, then a line for each item with its units and its shelf."""
    lines = [f"{warehouse.name} (emergency)" if warehouse.emergency else warehouse.name]
    for item in warehouse.items():
        lines.append(f"{item.sku}: {warehouse.on_hand(item.sku)} units ({warehouse.shelf_of(item.sku)})")
    return "\n".join(lines)
