"""The plugins that come with every app, and their options from the file."""
from dataclasses import dataclass

from settingskit.convert import to_bool, to_int
from settingskit.errors import ConfigError
from settingskit.parser import Sections
from settingskit.reading import read_section

_READ = {str: str, int: to_int, bool: to_bool}


@dataclass(frozen=True)
class Plugin:
    name: str
    api: int  # The version of our plugin interface that it was written for. The newest is 3.
    options: dict[str, str | int | bool]  # What the plugin works with.


BUILT_IN = [
    Plugin("search", 3, {"engine": "simple", "max-hits": 20, "highlight": True}),
    Plugin("feed", 2, {"title": "New entries", "length": 10}),
    Plugin("smileys", 1, {"style": "classic"}),
]


def load_plugins(sections: Sections, plugins: list[Plugin]) -> dict[str, dict[str, str | int | bool]]:
    """The options of every plugin that is switched on, by its name."""
    names = {f"plugin.{plugin.name}" for plugin in plugins}
    for name in sections:
        if name.startswith("plugin.") and name not in names:
            raise ConfigError(f"[{name}] is for a plugin that we do not have")
    loaded = {}
    for plugin in plugins:
        section = read_section(sections, f"plugin.{plugin.name}", [*plugin.options, "enabled"])
        if to_bool(section.pop("enabled", "yes")):
            changed = {key: _READ[type(plugin.options[key])](text) for key, text in section.items()}
            loaded[plugin.name] = plugin.options | changed
    return loaded
