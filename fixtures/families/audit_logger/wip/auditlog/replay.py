"""Show old events again: python -m auditlog.replay data/events.json"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from itertools import pairwise
from typing import Any

from auditlog.console import ConsoleSink
from auditlog.event import load_events
from auditlog.settings import Settings
from auditlog.summary import daily_summary


def pauses(events: list[dict[str, Any]], speed: float = 1.0) -> list[float]:
    """Seconds to wait after each event but the last. TODO: an option --speed that uses this."""
    times = [event["time"] for event in events]
    return [(later - earlier).total_seconds() / speed for earlier, later in pairwise(times)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="replay")
    parser.add_argument("file")
    parser.add_argument("--day", type=date.fromisoformat, help="only count the events of this day, like 2026-03-03")
    args = parser.parse_args(argv)

    events = load_events(args.file)
    if args.day:
        for level, number in daily_summary(events, args.day).items():
            print(f"{level:<9} {number}")
        return 0
    console = ConsoleSink(sys.stdout, Settings("replay", debug=True))
    for event in events:
        console.write(event)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
