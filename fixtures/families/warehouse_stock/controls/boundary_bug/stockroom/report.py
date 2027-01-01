"""Stock report for the morning meeting."""
from stockroom.warehouse import Warehouse


def stock_report(warehouse: Warehouse) -> str:
    """The name of the warehouse, then a line for each item with its available units and its shelves."""
    lines = [f"{warehouse.name} (emergency)" if warehouse.emergency else warehouse.name]
    for item in warehouse.items():
        shelves = ", ".join(sorted(warehouse.shelves_of(item.sku)))
        lines.append(f"{item.sku}: {warehouse.available(item.sku)} units ({shelves})")
    return "\n".join(lines)
