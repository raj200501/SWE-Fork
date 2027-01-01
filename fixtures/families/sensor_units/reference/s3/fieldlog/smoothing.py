"""Smooth out single odd readings."""
from __future__ import annotations

from collections.abc import Sequence
from statistics import fmean


def smooth(values: Sequence[float], window: int) -> list[float]:
    """Replace every value by the mean of itself and up to ``window - 1`` values before it."""
    if window < 1:
        raise ValueError(f"window must be at least 1, not {window}")
    return [fmean(values[max(0, end - window):end]) for end in range(1, len(values) + 1)]
