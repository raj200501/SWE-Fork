"""The plugins that come with every app, and their options from the file."""
from dataclasses import dataclass

from settingskit.convert import to_bool, to_int
from settingskit.parser import Sections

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
    loaded = {}
    for plugin in plugins:
        section = sections.get(f"plugin.{plugin.name}", {})
        if to_bool(section.get("enabled", "yes")):
            loaded[plugin.name] = {
                key: _READ[type(default)](section[key]) if key in section else default
                for key, default in plugin.options.items()
            }
    return loaded
