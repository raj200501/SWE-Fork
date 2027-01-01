"""Numbers for the office."""
from datetime import date, datetime, time, timedelta

from notify.outbox import Outbox


def daily_summary(outbox: Outbox, day: date) -> dict[str, int]:
    """How many deliveries went out on one day, for every channel that was used on that day."""
    begin = datetime.combine(day, time.min)
    end = begin + timedelta(days=1)
    counts: dict[str, int] = {}
    for delivery in outbox.sent:
        if begin <= delivery.at <= end:
            counts[delivery.channel] = counts.get(delivery.channel, 0) + 1
    return counts
