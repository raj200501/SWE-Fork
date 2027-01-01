"""Look into a book from the terminal: python -m billing.cli data/demo.toml overdue 2026-03-10"""
from __future__ import annotations

import sys
from datetime import date

from billing.book import Book, load_book
from billing.money import euros
from billing.overdue import overdue
from billing.quotes import first_month
from billing.summary import month_summary


def show_quote(book: Book, customer_id: str, plan_code: str, seats: str) -> None:
    quote = first_month(book.customer(customer_id), book.plans[plan_code], int(seats))
    print(f"Quote for {quote.name}")
    for line in quote.lines:
        print(f"  {line.text}: {euros(line.amount)}")
    print(f"  Total with tax: {euros(quote.total)}")


def show_summary(book: Book, year: str, month: str) -> None:
    for name, value in month_summary(book, int(year), int(month)).items():
        print(f"{name}: {value if name == 'receipts' else euros(value)}")


def show_overdue(book: Book, today: str) -> None:
    for number, late in overdue(book, date.fromisoformat(today)):
        print(f"Receipt {number}: {late} days late")


COMMANDS = {"quote": show_quote, "summary": show_summary, "overdue": show_overdue}

if __name__ == "__main__":
    path, command, *rest = sys.argv[1:]
    COMMANDS[command](load_book(path), *rest)
