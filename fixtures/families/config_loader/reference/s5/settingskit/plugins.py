"""The plugins that come with every app, and their options from the file."""
import warnings
from dataclasses import dataclass

from settingskit.convert import to_bool, to_int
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
    """The options of every plugin that is switched on, by its name.

    Plugins below api 3 may have keys that they do not declare. These stay texts and cause a warning.
    """
    loaded = {}
    for plugin in plugins:
        name = f"plugin.{plugin.name}"
        known = [*plugin.options, "enabled"]
        extra = [key for key in sections.get(name, {}) if key not in known] if plugin.api < 3 else []
        for key in extra:
            warnings.warn(f"[{name}] has a key that the plugin does not declare: {key}", stacklevel=2)
        section = read_section(sections, name, known + extra)
        if to_bool(section.pop("enabled", "yes")):
            changed = {key: _READ[type(plugin.options.get(key, ""))](text) for key, text in section.items()}
            loaded[plugin.name] = plugin.options | changed
    return loaded
