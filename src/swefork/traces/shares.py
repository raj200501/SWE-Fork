"""Shares among units that come in clusters, with limits that also hold for few and unequal clusters.

Conversations of one person or about one repository can be alike, and then they tell less than as many independent ones.
Where a few people supply most of them, even how alike they are is hardly known, and the usual bootstrap over clusters
gives limits that are too close. ``METHOD`` says what is done instead, ``check_intervals`` shows how well it works.
"""
from __future__ import annotations

import math
import random
from collections import Counter
from collections.abc import Hashable, Iterable, Sequence
from functools import cache
from itertools import product
from statistics import fmean
from typing import Any

from swefork.analysis.stats import Z95, Interval
from swefork.traces.funnel import ratio

METHOD = ("Exact binomial limits for the number of independent units that would tell as much as the clusters do (Korn "
          "and Graubard, Survey Methodology 24, 1998). The degrees of freedom are the effective number of clusters "
          "minus one, because a few clusters hold many of the units.")
TAIL = 0.025
CHECK_SEED, ROUNDS = 20270105, 1000
SHARES, LIKENESS = (0.003, 0.01, 0.03, 0.1, 0.3, 0.6), (0.01, 0.03, 0.1)


def beta_below(x: float, a: float, b: float) -> float:
    """How much of a beta distribution lies below x, from the continued fraction of the incomplete beta function."""
    if not 0 < x < 1:
        return float(x >= 1)
    if x > (a + 1) / (a + b + 2):  # The fraction converges fast on the other side only.
        return 1 - beta_below(1 - x, b, a)
    rest = 1.0
    for n in range(20 + 2 * math.isqrt(round(a + b)), -1, -1):
        odd = (a + n) * (a + b + n) * x / ((a + 2 * n) * (a + 2 * n + 1))
        even = (n + 1) * (b - n - 1) * x / ((a + 2 * n + 1) * (a + 2 * n + 2))
        rest = 1 - odd / (1 + even / rest)
    log = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    return math.exp(log) / (a * rest)


def unlikely(share: float, hits: float, total: float) -> bool:
    """Would this share make the count, or a more extreme one, rarer than 2.5 percent? Counts need not be whole."""
    at_least = beta_below(share, hits, total - hits + 1) if hits > 0 else 1.0
    at_most = 1 - beta_below(share, hits + 1, total - hits) if hits < total else 1.0
    return min(at_least, at_most) < TAIL


@cache
def exact(hits: float, total: float) -> Interval:
    """Clopper-Pearson interval: every share that does not make the count unlikely."""
    def end(outside: float) -> float:
        inside = hits / total
        for _ in range(50):
            middle = (inside + outside) / 2
            inside, outside = (inside, middle) if unlikely(middle, hits, total) else (middle, outside)
        return inside
    return Interval(end(0.0), end(1.0)) if total else Interval(0.0, 1.0)


@cache
def _kept_with(clusters: float) -> float:
    """What a sample is still worth if so few clusters have to show how much they differ.

    It is the squared ratio of the normal limit to that of Student's t distribution.
    """
    degrees = clusters - 1
    if degrees <= 0:
        return 0.0  # One cluster says nothing about others.
    low, high = 0.0, 1.0
    for _ in range(50):
        middle = (low + high) / 2
        low, high = (middle, high) if beta_below(middle, degrees / 2, 0.5) < 2 * TAIL else (low, middle)
    return Z95**2 * low / (degrees * (1 - low))


def independent_units(hits: Sequence[int], sizes: Sequence[int]) -> float:
    """How many independent units would tell as much about the share as these clusters?"""
    total, share = sum(sizes), sum(hits) / sum(sizes)
    if not (kept := _kept_with(total**2 / sum(size**2 for size in sizes))):
        return 0.0
    squares = math.fsum((found - share * size) ** 2 for found, size in zip(hits, sizes, strict=True))
    variance = len(sizes) / (len(sizes) - 1) * squares / total**2
    return kept * min(total, share * (1 - share) / variance if variance else total)


def share_in_clusters(units: Iterable[tuple[Hashable, bool]], scale: int | None = None) -> dict[str, Any]:
    """Share of true values. Every unit names its cluster. With ``scale``, also what it makes among that many units."""
    hits: Counter[Hashable] = Counter()
    sizes: Counter[Hashable] = Counter()
    for cluster, value in units:
        hits[cluster] += value
        sizes[cluster] += 1
    count, total = hits.total(), sizes.total()
    worth = independent_units([hits[cluster] for cluster in sizes], [*sizes.values()]) if total else 0.0
    limits = exact(worth * (count / total), worth) if total else exact(0, 0)
    found = {"count": count, "of": total, "share": ratio(count, total), "low": round(limits.low, 6),
             "high": round(limits.high, 6), "clusters": len(sizes), "worth_independent_units": round(worth, 1)}
    if scale is not None and total:
        found["estimated_number"] = {"of": scale, "number": round(scale * count / total),
                                     "low": round(scale * limits.low), "high": round(scale * limits.high)}
    return found


def check_intervals(sizes: Sequence[int]) -> dict[str, Any]:
    """Invent data with the real cluster sizes, and count how often the limits hold the true share.

    Every cluster gets a share of its own, drawn around the true one. How much these differ is given by the likeness,
    which is the correlation of two units in one cluster.
    """
    rng, cases = random.Random(CHECK_SEED), []
    for share, likeness in product(SHARES, LIKENESS):
        a, b = (part * (1 - likeness) / likeness for part in (share, 1 - share))
        held = 0
        for _ in range(ROUNDS):
            hits = [rng.binomialvariate(size, rng.betavariate(a, b)) for size in sizes]
            worth = independent_units(hits, sizes)
            held += not unlikely(share, worth * (sum(hits) / sum(sizes)), worth)
        cases.append({"share": share, "likeness": likeness, "held": held / ROUNDS})
    every = [case["held"] for case in cases]
    return {"seed": CHECK_SEED, "rounds_per_case": ROUNDS, "lowest": min(every), "mean": round(fmean(every), 6),
            "cases": cases}
