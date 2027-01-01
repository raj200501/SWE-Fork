"""Coupons that take a part off an invoice."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


class CouponExpired(ValueError):
    """The last day of the coupon has passed."""


@dataclass(frozen=True)
class Coupon:
    code: str
    percent: int
    last_day: date
