"""The first line that an app writes to its log."""
from settingskit.parser import Sections


def startup_line(sections: Sections) -> str:
    """For example: Guest book is running on http://0.0.0.0:8080 (log level: info)"""
    server = sections.get("server", {})
    name = server.get("name", "Unnamed app")
    host = server.get("host", "127.0.0.1")
    port = server.get("port", "8080")
    level = sections.get("log", {}).get("level", "info")
    return f"{name} is running on http://{host}:{port} (log level: {level})"
