"""The database of an app: section [database]."""
from dataclasses import dataclass

from settingskit.convert import to_bool, to_int, to_list
from settingskit.errors import ConfigError
from settingskit.parser import Sections
from settingskit.reading import read_section


@dataclass(frozen=True)
class DatabaseSettings:
    url: str
    pool_size: int
    read_only: bool
    replicas: list[str]


def load_database(sections: Sections, profile: str | None = None) -> DatabaseSettings:
    section = read_section(sections, "database", ("url", "pool-size", "read-only", "replicas"), profile)
    if "url" not in section:
        raise ConfigError("[database] needs a url")
    return DatabaseSettings(
        url=section["url"],
        pool_size=to_int(section.get("pool-size", "5")),
        read_only=to_bool(section.get("read-only", "no")),
        replicas=to_list(section.get("replicas", "")),
    )
