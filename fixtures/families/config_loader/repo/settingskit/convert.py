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
