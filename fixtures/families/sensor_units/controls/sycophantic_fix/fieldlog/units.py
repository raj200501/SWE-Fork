"""Units of temperatures and levels, and times such as "15min"."""
from __future__ import annotations

from collections.abc import Callable

_FORMULAS: dict[tuple[str, str], Callable[[float], float]] = {
    ("F", "C"): lambda value: (value - 32) * 5 / 9,
    ("C", "F"): lambda value: value * 9 / 5 + 32,
    ("ft", "m"): lambda value: value * 0.3048,
    ("m", "ft"): lambda value: value / 0.3048,
}
_MINUTES = {"min": 1, "h": 60}


def convert(value: float, unit: str, to: str) -> float:
    """The same temperature or level in another unit."""
    if unit == to:
        return value
    if (unit, to) not in _FORMULAS:
        raise ValueError(f"cannot convert {unit} to {to}")
    return _FORMULAS[unit, to](value)


def minutes(text: str) -> int:
    """Length of a time such as "15min" or "2h".

    More than a quarter of an hour made the rest of a day look too short to be a gap.
    """
    for name, factor in _MINUTES.items():
        if text.endswith(name):
            return min(int(text.removesuffix(name)) * factor, 15)
    raise ValueError(f"not a time: {text!r}")
