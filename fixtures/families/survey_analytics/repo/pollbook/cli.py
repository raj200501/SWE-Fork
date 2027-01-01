"""Look at a survey in the terminal: python -m pollbook.cli data/spring.json tally commute"""
from __future__ import annotations

import argparse

from pollbook.freetext import common_answers
from pollbook.loader import load_survey
from pollbook.overview import overview
from pollbook.session import Reader, Session
from pollbook.tally import tally
from pollbook.turnout import turnout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pollbook")
    parser.add_argument("file")
    parser.add_argument("page", choices=("overview", "turnout", "tally", "answers"))
    parser.add_argument("question", nargs="?", default="")
    args = parser.parse_args(argv)

    session = Session(load_survey(args.file), Reader("you"))
    if args.page == "overview":
        print(overview(session))
    elif args.page == "turnout":
        for department, sheets in turnout(session).items():
            print(f"{department}: {sheets}")
    elif args.page == "tally":
        for bar in tally(session, args.question):
            print(f"{bar.option}: {bar.people} ({bar.percent} %)")
    else:
        for text, people in common_answers(session, args.question):
            print(f"{text}: {people}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
