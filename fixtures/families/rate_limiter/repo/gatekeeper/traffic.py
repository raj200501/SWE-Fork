"""Reads requests from a CSV file."""
from __future__ import annotations

import csv
from datetime import datetime

from gatekeeper.request import Request


def read_traffic(path: str) -> list[Request]:
    with open(path, encoding="utf-8", newline="") as file:
        return [Request(row["tenant"], row["route"], int(datetime.fromisoformat(row["at"]).timestamp()),
                        row["client"], row["user"], int(row["size"]))
                for row in csv.DictReader(file)]
