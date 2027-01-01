"""Look into the contacts file of a phone: python -m addressbook.cli data/phone.vcf find holm"""
import argparse
from pathlib import Path

from addressbook.badges import badge
from addressbook.birthdays import birthdays_in
from addressbook.cards import import_cards
from addressbook.mailing import recipients
from addressbook.models import Book
from addressbook.search import find


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="addressbook")
    parser.add_argument("file", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("find").add_argument("words")
    commands.add_parser("birthdays").add_argument("month", type=int)
    commands.add_parser("mailing")
    commands.add_parser("badges")
    args = parser.parse_args(argv)

    book = Book(args.file.stem)
    report = import_cards(book, args.file.read_text(encoding="utf-8"), args.file.stem)
    print(f"{len(report.added)} contacts, {report.skipped} skipped")
    if args.command == "find":
        for contact in find(book, args.words):
            print(contact.name or "-", contact.email or "-", contact.phone or "-", sep="\t")
    elif args.command == "birthdays":
        for day, name in birthdays_in(book, args.month):
            print(f"{day:2}. {name}")
    elif args.command == "mailing":
        print(", ".join(recipients(book)))
    else:
        print("\n".join(badge(contact.name) for contact in book.contacts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
