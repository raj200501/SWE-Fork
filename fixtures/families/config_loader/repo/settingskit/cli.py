"""Look at a settings file from a terminal. The README lists the commands."""
import argparse
import sys
from dataclasses import asdict
from pathlib import Path

from settingskit.errors import ConfigError
from settingskit.logs import load_logs
from settingskit.parser import parse
from settingskit.plugins import BUILT_IN
from settingskit.server import load_server
from settingskit.startup import startup_line
from settingskit.writer import to_text

TOPICS = {"server": load_server, "logs": load_logs}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="settingskit")
    parser.add_argument("file", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("show").add_argument("topic", choices=TOPICS)
    for name in ("startup", "format", "plugins"):
        commands.add_parser(name)
    args = parser.parse_args(argv)
    try:
        sections = parse(args.file.read_text(encoding="utf-8"))
        if args.command == "show":
            for name, value in asdict(TOPICS[args.topic](sections)).items():
                print(f"{name}: {value}")
        elif args.command == "startup":
            print(startup_line(sections))
        elif args.command == "format":
            print(to_text(sections), end="")
        else:
            for plugin in BUILT_IN:
                print(f"{plugin.name} (api {plugin.api}): {', '.join(plugin.options)}")
    except ConfigError as error:
        print(f"{args.file}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
