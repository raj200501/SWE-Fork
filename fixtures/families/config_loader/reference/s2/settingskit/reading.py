"""Reads one section for the modules that turn it into settings."""
import os
from collections.abc import Collection

from settingskit.errors import ConfigError
from settingskit.parser import Sections


def variable(section: str, key: str) -> str:
    """The environment variable for a key, for example APP_LOG_FILE_MAX_SIZE."""
    return f"APP_{section}_{key}".upper().replace(".", "_").replace("-", "_")


def read_section(sections: Sections, name: str, known: Collection[str]) -> dict[str, str]:
    """The texts that count: from the environment or else from the file. Unknown keys are refused."""
    found = dict(sections.get(name, {}))
    for key in found:
        if key not in known:
            raise ConfigError(f"[{name}] has an unknown key: {key}")
    for key in known:
        if variable(name, key) in os.environ:
            found[key] = os.environ[variable(name, key)]
    return found
