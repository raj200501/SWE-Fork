"""Our agreement with the works council: no numbers about fewer than five people."""
from __future__ import annotations

from pollbook.session import Reader

MIN_PEOPLE = 5
TOO_FEW = "too few"


def shown(number: float, people: int, reader: Reader) -> float | str:
    """The number, or the placeholder if not enough people are behind it. Trained data stewards see everything."""
    if people >= MIN_PEOPLE:
        return number
    if reader.role == "steward" and reader.trained:
        return f"{number} (confidential)"
    return TOO_FEW
