"""Reads one section for the modules that turn it into settings."""
import os
import warnings
from collections.abc import Collection

from settingskit.errors import ConfigError
from settingskit.parser import Sections


def variable(section: str, key: str) -> str:
    """The environment variable for a key, for example APP_LOG_FILE_MAX_SIZE."""
    return f"APP_{section}_{key}".upper().replace(".", "_").replace("-", "_")


def read_section(sections: Sections, name: str, known: Collection[str], profile: str | None = None) -> dict[str, str]:
    """The texts that count: from the environment, else from the profile, else from the plain section.

    Unknown keys are kept with a warning. A profile that the file never mentions is refused.
    """
    parts = [name]
    if profile is not None:
        if not any(part.endswith(f"@{profile}") for part in sections):
            raise ConfigError(f"no section belongs to the profile {profile}")
        parts.append(f"{name}@{profile}")
    found = {}
    for part in parts:
        for key, text in sections.get(part, {}).items():
            if key not in known:
                warnings.warn(f"[{part}] has an unknown key: {key}", stacklevel=3)
            found[key] = text
    for key in {**dict.fromkeys(known), **found}:
        if variable(name, key) in os.environ:
            found[key] = os.environ[variable(name, key)]
    return found
