"""Reads the JSON file that our old system writes every night."""
import json

from stockroom.items import Item
from stockroom.warehouse import Warehouse


def load_warehouses(path: str) -> dict[str, Warehouse]:
    """All warehouses in the file, by name."""
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    return {row["name"]: _warehouse(row) for row in data["warehouses"]}


def _warehouse(row: dict) -> Warehouse:
    warehouse = Warehouse(row["name"], row.get("emergency", False))
    for entry in row["items"]:
        item = Item(entry["sku"], entry["name"], entry.get("pack_size", 1), entry.get("minimum", 0))
        warehouse.add_item(item, entry["shelf"])
        warehouse.put_away(item.sku, entry["units"])
    for entry in row["reservations"]:
        reservation = warehouse.reservations.add(entry["sku"], entry["units"], entry["customer"])
        if entry.get("released"):
            warehouse.reservations.release(reservation.number)
    return warehouse
