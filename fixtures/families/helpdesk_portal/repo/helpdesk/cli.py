"""Try the pages from a terminal: python -m helpdesk.cli data/sample.json list c1"""
from __future__ import annotations

import argparse

from helpdesk.export import export_csv
from helpdesk.listing import ticket_list
from helpdesk.search import search_tickets
from helpdesk.store import load_store


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="helpdesk")
    parser.add_argument("file")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list").add_argument("customer")
    search = commands.add_parser("search")
    search.add_argument("customer")
    search.add_argument("words")
    commands.add_parser("export")
    args = parser.parse_args(argv)

    store = load_store(args.file)
    if args.command == "list":
        print("\n".join(ticket_list(store, args.customer)))
    elif args.command == "search":
        print("\n".join(f"#{ticket_id}" for ticket_id in search_tickets(store, args.customer, args.words)))
    else:
        print(export_csv(store), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
