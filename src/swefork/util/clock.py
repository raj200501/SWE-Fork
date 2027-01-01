"""Time helpers. Gemini daily quotas reset at midnight Pacific, so quota days are Pacific dates."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")


def utc_now() -> datetime:
    return datetime.now(UTC)


def iso(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def quota_day(moment: datetime) -> str:
    """The Pacific calendar date that a request counts against."""
    return moment.astimezone(PACIFIC).date().isoformat()


def next_quota_reset(moment: datetime) -> datetime:
    """The next midnight Pacific, in UTC. Correct across daylight-saving changes."""
    tomorrow = moment.astimezone(PACIFIC).date() + timedelta(days=1)
    return datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=PACIFIC).astimezone(UTC)
