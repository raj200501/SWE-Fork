"""Exchange rates, and foreign money in euros."""
from __future__ import annotations

from datetime import date
from decimal import ROUND_DOWN, Decimal


class NoRate(LookupError):
    """There is no rate that we could use for a currency."""


class Bank:
    """Exchange rates by currency and day."""

    def __init__(self) -> None:
        self._rates: dict[str, dict[date, Decimal]] = {}

    def set_rate(self, currency: str, day: date, rate: str) -> None:
        self._rates.setdefault(currency, {})[day] = Decimal(rate)

    def rate(self, currency: str, day: date) -> Decimal:
        """The rate of that day, or the last one before it if that day has none."""
        if currency == "EUR":
            return Decimal(1)
        by_day = self._rates.get(currency, {})
        newest = max((known for known in by_day if known <= day), default=None)
        if newest is None:
            raise NoRate(f"{currency} on {day}")
        return by_day[newest]

    def to_euro(self, amount: int, currency: str, day: date) -> int:
        """Euro cents for an amount of that day. The rest is cut off, so that equal receipts stay equal."""
        return int((amount * self.rate(currency, day)).quantize(Decimal(1), ROUND_DOWN))
