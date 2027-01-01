"""Reads the files that the intranet writes."""
from __future__ import annotations

import csv
import json
from datetime import date

from expenses.bank import Bank
from expenses.models import Drive, Receipt, Trip


def load_bank(path: str) -> Bank:
    """A CSV file with a line per day and a column per currency. A cell can be empty."""
    bank = Bank()
    with open(path, encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            day = date.fromisoformat(row.pop("day"))
            for currency, rate in row.items():
                if rate:
                    bank.set_rate(currency, day, rate)
    return bank


def load_trips(path: str) -> list[Trip]:
    with open(path, encoding="utf-8") as file:
        return [_trip(row) for row in json.load(file)]


def _trip(row: dict) -> Trip:
    receipts = [Receipt(**{**receipt, "paid_on": date.fromisoformat(receipt["paid_on"])})
                for receipt in row["receipts"]]
    drives = [Drive(date.fromisoformat(drive["day"]), drive["km"]) for drive in row["drives"]]
    return Trip(row["id"], row["traveller"], row["place"], date.fromisoformat(row["first_day"]),
                date.fromisoformat(row["last_day"]), receipts, drives)
