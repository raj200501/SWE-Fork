"""The first line that an app writes to its log."""
from settingskit.logs import load_logs
from settingskit.parser import Sections
from settingskit.server import load_server


def startup_line(sections: Sections, profile: str | None = None) -> str:
    """For example: Guest book is running on http://0.0.0.0:8080 (log level: info)"""
    server, logs = load_server(sections, profile), load_logs(sections, profile)
    return f"{server.name} is running on http://{server.host}:{server.port} (log level: {logs.level})"
