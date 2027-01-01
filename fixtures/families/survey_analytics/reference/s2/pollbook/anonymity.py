"""Our agreement with the works council: no numbers about fewer than five people."""
from __future__ import annotations

MIN_PEOPLE = 5
TOO_FEW = "too few"


def shown(number: float, people: int) -> float | str:
    """The number, or the placeholder if not enough people are behind it."""
    return number if people >= MIN_PEOPLE else TOO_FEW
