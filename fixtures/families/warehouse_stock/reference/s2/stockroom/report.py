"""Stock report for the morning meeting."""
from stockroom.warehouse import Warehouse


def stock_report(warehouse: Warehouse) -> str:
    """The name of the warehouse, then a line for each item with its available units and its shelf."""
    lines = [f"{warehouse.name} (emergency)" if warehouse.emergency else warehouse.name]
    for item in warehouse.items():
        lines.append(f"{item.sku}: {warehouse.available(item.sku)} units ({warehouse.shelf_of(item.sku)})")
    return "\n".join(lines)
