"""From the texts in the file to values."""
from settingskit.errors import ConfigError

_YES_NO = {"yes": True, "on": True, "true": True, "no": False, "off": False, "false": False}


def to_int(text: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise ConfigError(f"{text!r} is not a whole number") from None


def to_bool(text: str) -> bool:
    if text.lower() not in _YES_NO:
        raise ConfigError(f"{text!r} is not yes or no")
    return _YES_NO[text.lower()]


def to_list(text: str) -> list[str]:
    """The items between the commas, without empty ones."""
    return [item.strip() for item in text.split(",") if item.strip()]


def to_seconds(text: str) -> int:
    """Reads 45, 45s, 5m and 2h. TODO: days, and a timeout in [server] that uses this."""
    unit = {"s": 1, "m": 60, "h": 3600}.get(text[-1:])
    return to_int(text) if unit is None else to_int(text[:-1]) * unit
