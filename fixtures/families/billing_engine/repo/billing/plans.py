"""Plans, and who has subscribed to them."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Plan:
    code: str
    name: str
    price: int  # Per seat and month.
    day_price: int  # Per seat and day.
    setup_fee: int = 0


@dataclass(frozen=True)
class Subscription:
    customer_id: str
    plan_code: str
    seats: int
    started: date
    ended: date | None = None
    unused_days: int = 0  # Days of the last month on which it was paused.

    def active_on(self, day: date) -> bool:
        """True from the day it started to the day it ended, including both."""
        return self.started <= day and (self.ended is None or day <= self.ended)
