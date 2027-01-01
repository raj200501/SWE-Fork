"""What an app logs and where: sections [log] and [log.file]."""
from dataclasses import dataclass

from settingskit.convert import to_int
from settingskit.errors import ConfigError
from settingskit.parser import Sections
from settingskit.reading import read_section

LEVELS = ("debug", "info", "warning", "error")


@dataclass(frozen=True)
class LogSettings:
    level: str
    path: str | None  # None means that the log goes to the terminal.
    max_size: int  # In megabytes.


def load_logs(sections: Sections, profile: str | None = None) -> LogSettings:
    level = read_section(sections, "log", ("level",), profile).get("level", "info")
    if level not in LEVELS:
        raise ConfigError(f"[log] level must be one of {', '.join(LEVELS)}, not {level}")
    file = read_section(sections, "log.file", ("path", "max-size"), profile)
    return LogSettings(level, file.get("path"), to_int(file.get("max-size", "10")))
