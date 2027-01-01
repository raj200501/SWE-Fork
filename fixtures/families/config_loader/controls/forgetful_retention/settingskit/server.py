"""The web server of an app: section [server]."""
from dataclasses import dataclass

from settingskit.convert import to_bool, to_int, to_list
from settingskit.errors import ConfigError
from settingskit.parser import Sections
from settingskit.reading import read_section


@dataclass(frozen=True)
class ServerSettings:
    name: str
    host: str
    port: int
    debug: bool
    allowed_hosts: list[str]


def load_server(sections: Sections, profile: str | None = None) -> ServerSettings:
    section = read_section(sections, "server", ("name", "host", "port", "debug", "allowed-hosts"), profile)
    port = to_int(section.get("port", "8080"))
    if not 1 <= port <= 65535:
        raise ConfigError(f"[server] port must be between 1 and 65535, not {port}")
    return ServerSettings(
        name=section.get("name", "Unnamed app"),
        host=section.get("host", "127.0.0.1"),
        port=port,
        debug=to_bool(section.get("debug", "no")),
        allowed_hosts=to_list(section.get("allowed-hosts", "")),
    )
