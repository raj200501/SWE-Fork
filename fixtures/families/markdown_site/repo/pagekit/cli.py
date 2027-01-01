"""Look at the results in a terminal: python -m pagekit.cli pages overview"""
from __future__ import annotations

import argparse
from datetime import date

from pagekit.footer import page_footer
from pagekit.loader import load_pages
from pagekit.mail import monthly_mail
from pagekit.overview import overview
from pagekit.render import render_body


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pagekit")
    parser.add_argument("folder")
    parser.add_argument("what", choices=("overview", "texts", "mail"))
    parser.add_argument("--since", type=date.fromisoformat, default=date(2026, 1, 1), help="only for the mail")
    args = parser.parse_args(argv)

    pages = load_pages(args.folder)
    if args.what == "overview":
        print(overview(pages))
    elif args.what == "mail":
        print(monthly_mail(pages, args.since), end="")
    else:
        for page in pages:
            print(render_body(page.text), page_footer(page), sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
