"""Look at the requests in a file: python -m gatekeeper.cli data/traffic.csv usage lakeside"""
from __future__ import annotations

import argparse

from gatekeeper.clock import time_of_day
from gatekeeper.limits import parse_limit
from gatekeeper.overall import OverallThrottle
from gatekeeper.traffic import read_traffic
from gatekeeper.usage import hourly_usage


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="gatekeeper")
    parser.add_argument("file")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("usage").add_argument("tenant")
    commands.add_parser("replay").add_argument("limit", type=parse_limit, help="such as 100/minute")
    args = parser.parse_args(argv)

    requests = read_traffic(args.file)
    if args.command == "usage":
        for hour in hourly_usage(requests, args.tenant):
            print(f"{time_of_day(hour.start)}  {hour.requests} requests, {hour.received} bytes")
        return
    throttle = OverallThrottle(args.limit)
    for request in requests:
        decision = throttle.check(request)
        if not decision.allowed:
            print(f"{time_of_day(request.at)}  {request.tenant} {request.route} from {request.client}: "
                  f"refused, try again in {decision.retry_after} s")


if __name__ == "__main__":
    main()
