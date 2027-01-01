"""Exchange rates, and foreign money in euros."""
from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal


class NoRate(LookupError):
    """There is no rate that we could use for a currency."""


class Bank:
    """Exchange rates by currency and day."""

    def __init__(self) -> None:
        self._rates: dict[str, dict[date, Decimal]] = {}

    def set_rate(self, currency: str, day: date, rate: str) -> None:
        self._rates.setdefault(currency, {})[day] = Decimal(rate)

    def rate(self, currency: str) -> Decimal:
        """The newest rate of the currency."""
        if currency == "EUR":
            return Decimal(1)
        if currency not in self._rates:
            raise NoRate(currency)
        by_day = self._rates[currency]
        return by_day[max(by_day)]

    def to_euro(self, amount: int, currency: str) -> int:
        """Euro cents for an amount, rounded to a whole cent. Half a cent goes up."""
        return int((amount * self.rate(currency)).quantize(Decimal(1), ROUND_HALF_UP))
