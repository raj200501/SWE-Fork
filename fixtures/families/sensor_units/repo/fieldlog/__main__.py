"""Look at a log in the terminal: python -m fieldlog data/sample.json latest mill"""
from __future__ import annotations

import argparse
from datetime import date

from fieldlog.board import latest
from fieldlog.export import export_csv
from fieldlog.gaps import find_gaps
from fieldlog.log import FieldLog


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fieldlog")
    parser.add_argument("file")
    views = parser.add_subparsers(dest="view", required=True)
    views.add_parser("latest").add_argument("site")
    views.add_parser("export").add_argument("site")
    gaps = views.add_parser("gaps")
    gaps.add_argument("sensor")
    gaps.add_argument("day", type=date.fromisoformat)
    args = parser.parse_args(argv)

    log = FieldLog.from_file(args.file)
    if args.view == "latest":
        for tile in latest(log, args.site):
            print(f"{tile.at:%d %b %H:%M}  {tile.sensor}: {tile.value} {tile.unit}")
    elif args.view == "export":
        print(export_csv(log, args.site), end="")
    else:
        for start, end in find_gaps(log, args.sensor, args.day):
            print(f"{start:%d %b %H:%M} to {end:%d %b %H:%M}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
