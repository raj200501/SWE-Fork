"""Reads the CSV files in data/."""
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

from shop.catalog import Catalog
from shop.models import Order, Product


def _rows(path: str | Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def load_catalog(path: str | Path) -> Catalog:
    return Catalog(
        Product(
            sku=row["sku"],
            name=row["name"],
            category=row["category"],
            price=Decimal(row["price"]),
            stock=int(row["stock"]),
            added=date.fromisoformat(row["added"]),
            sale=int(row["sale"] or 0),
            restock_on=date.fromisoformat(row["restock_on"]) if row["restock_on"] else None,
            tags=tuple(row["tags"].split("|")) if row["tags"] else (),
        )
        for row in _rows(path)
    )


def load_orders(path: str | Path) -> list[Order]:
    """The orders as they are in the file. Pieces look like ``PEN-01:1 INK-02:3``."""
    orders = []
    for row in _rows(path):
        pairs = [pair.split(":") for pair in row["pieces"].split()]
        pieces = {sku: int(count) for sku, count in pairs}
        orders.append(Order(int(row["number"]), date.fromisoformat(row["day"]), pieces))
    return orders
