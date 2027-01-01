"""One-off charges: a single thing, billed right away."""
from __future__ import annotations

from datetime import date

from billing.book import Book
from billing.customers import due_date
from billing.money import TAX_PERCENT
from billing.records import Receipt


def charge_once(book: Book, customer_id: str, text: str, amount: int, day: date) -> Receipt:
    """Bill ``amount`` cents plus tax and keep the receipt in the book."""
    customer = book.customer(customer_id)
    tax = 0 if customer.tax_exempt else round(amount * TAX_PERCENT / 100)
    receipt = Receipt(len(book.receipts) + 1, customer_id, text, amount, tax, day, due_date(customer, day))
    book.receipts.append(receipt)
    return receipt
