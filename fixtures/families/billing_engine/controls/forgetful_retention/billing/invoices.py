"""One invoice for everything that is still open."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from billing.book import Book
from billing.coupons import Coupon, CouponExpired
from billing.customers import due_date
from billing.records import LineItem
from billing.tax import line_tax


class NothingToBill(ValueError):
    """The customer has no open items."""


@dataclass(frozen=True)
class Invoice:
    customer_id: str
    lines: list[LineItem]
    net: int
    tax: int
    due: date

    @property
    def total(self) -> int:
        return self.net + self.tax


def make_invoice(book: Book, customer_id: str, day: date, coupon: Coupon | None = None) -> Invoice:
    """Bill all open items of a customer together. A coupon adds a line with the discount."""
    customer = book.customer(customer_id)
    lines = book.open_items(customer_id)
    if not lines:
        raise NothingToBill(customer_id)
    net = sum(line.amount for line in lines)
    if coupon is not None:
        if day > coupon.last_day:
            raise CouponExpired(coupon.code)
        discount = net * coupon.percent // 100
        lines.append(LineItem(f"Coupon {coupon.code}", -discount))
        net -= discount
    tax = line_tax(customer, net)  # On what is left after the discount.
    book.close_items(customer_id)
    return Invoice(customer_id, lines, net, tax, due_date(customer, day))
