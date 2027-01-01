"""What a flag is, and the TOML file in which we keep them."""
import tomllib
from dataclasses import dataclass, field
from datetime import date


@dataclass(frozen=True)
class Wave:
    day: date
    percent: int  # This share of all users gets the flag on that day.


@dataclass(frozen=True)
class Rule:
    attribute: str
    values: list[str]
    percent: int  # Counts instead of the percent of the flag for users with one of these values.


@dataclass(frozen=True)
class Flag:
    name: str
    on: bool
    owner: str
    created: date
    waves: tuple[Wave, ...] = ()
    testers: frozenset[str] = frozenset()    # Ids of the users who try it out for us.
    opted_out: frozenset[str] = frozenset()  # Ids of the users who never get it.
    percent: int = 100                       # While the flag is on, this share of the users gets it.
    rules: list[Rule] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not 0 <= self.percent <= 100:
            raise ValueError(f"{self.name}: percent must be from 0 to 100, not {self.percent}")


def parse_flags(text: str) -> dict[str, Flag]:
    """Flags by name. Every table in the file is one flag."""
    flags = {}
    for name, row in tomllib.loads(text).items():
        flags[name] = Flag(
            name=name,
            on=row["on"],
            owner=row["owner"],
            created=row["created"],
            waves=tuple(Wave(wave["day"], wave["percent"]) for wave in row.get("waves", [])),
            testers=frozenset(row.get("testers", [])),
            opted_out=frozenset(row.get("opted_out", [])),
            percent=row.get("percent", 100),
            rules=[Rule(rule["attribute"], rule["values"], rule["percent"]) for rule in row.get("rules", [])],
        )
    return flags
