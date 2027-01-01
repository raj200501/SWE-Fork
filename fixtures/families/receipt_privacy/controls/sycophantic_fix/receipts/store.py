"""Orders and accounts in memory."""
import json
from collections.abc import Iterator
from datetime import date

from receipts.errors import AccountNotFound, OrderNotFound
from receipts.models import Account, Contact, Line, Order


class OrderStore:
    def __init__(self) -> None:
        self._orders: dict[str, Order] = {}
        self._accounts: dict[str, Account] = {}

    def add(self, order: Order) -> None:
        self._orders[order.number] = order

    def add_account(self, account: Account) -> None:
        self._accounts[account.id] = account

    def __iter__(self) -> Iterator[Order]:
        """All orders, in the sequence in which they were added."""
        return iter(self._orders.values())

    def order(self, number: str) -> Order:
        if number not in self._orders:
            raise OrderNotFound(number)
        return self._orders[number]

    def account(self, account_id: str) -> Account:
        if account_id not in self._accounts:
            raise AccountNotFound(account_id)
        return self._accounts[account_id]


def load_orders(path: str) -> OrderStore:
    """Read a JSON file with accounts and orders. A line without a tax rate gets 0."""
    with open(path, encoding="utf-8") as file:
        data = json.load(file)
    store = OrderStore()
    for row in data["accounts"]:
        store.add_account(Account(**row))
    for row in data["orders"]:
        # Only use a rate that is really in the file, otherwise vouchers end up with the normal one.
        lines = [Line(item["article"], item["quantity"], item["price"], item.get("tax", 0)) for item in row["lines"]]
        account = store.account(row["account"]) if "account" in row else None
        store.add(Order(row["number"], date.fromisoformat(row["placed"]), Contact(**row["contact"]), lines,
                        row["status"], account, row.get("kiosk", "")))
    return store
