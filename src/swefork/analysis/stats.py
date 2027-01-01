"""Statistics for paired yes/no outcomes that come in clusters.

A pair is two branches of one saved episode. If the difference between the branches has no
effect at all, each pair could as well have come out the other way round. That is all the test
over pairs needs, so it is exact although pairs of one task family resemble each other. But it
speaks about these families only. Whether an effect would also show in other families is the
question of the test and the interval over families.
"""
from __future__ import annotations

import math
import random
from bisect import bisect_left
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from statistics import NormalDist

Z95 = 1.959963984540054


@dataclass(frozen=True)
class Interval:
    low: float
    high: float


def wilson(successes: int, total: int, z: float = Z95) -> Interval:
    """Wilson score interval for a proportion. Well behaved near 0 and 1 and for small samples."""
    if total == 0:
        return Interval(0.0, 1.0)
    rate, square = successes / total, z * z
    middle = (rate + square / (2 * total)) / (1 + square / total)
    half = z * math.sqrt(rate * (1 - rate) / total + square / (4 * total * total)) / (1 + square / total)
    # At the edges the formula gives exactly 0 or 1; rounding must not push it past them.
    return Interval(0.0 if successes == 0 else max(0.0, middle - half),
                    1.0 if successes == total else min(1.0, middle + half))


def _half_tail(k: int, n: int) -> float:
    """P(X <= k) for X ~ Binomial(n, 1/2), computed with whole numbers."""
    return sum(math.comb(n, i) for i in range(k + 1)) / 2**n if k >= 0 else 0.0


@cache
def mcnemar_exact(only_first: int, only_second: int) -> float:
    """Exact two-sided McNemar test: are discordant pairs split like a fair coin?"""
    n = only_first + only_second
    return 1.0 if n == 0 else min(1.0, 2 * _half_tail(min(only_first, only_second), n))


def sign_flip_exact(values: Iterable[int | Fraction]) -> float:
    """Exact two-sided test: how often is a sum this far from zero if every sign is a coin toss?

    There is one value per pair or per family: by how much it favors the second branch, with its
    weight. All combinations of signs are counted, not sampled. With one value of 1 or -1 for
    each discordant pair, this is McNemar's exact test.
    """
    parts = [Fraction(value) for value in values if value]
    unit = math.lcm(*(part.denominator for part in parts))
    steps = [int(part * unit) for part in parts]
    unit = math.gcd(*steps)
    steps = [step // unit for step in steps]
    total, seen, n = sum(map(abs, steps)), abs(sum(steps)), len(steps)
    if not seen:
        return 1.0
    # One long number holds, for every s, the count of sign combinations whose positive values add up to s.
    bits = n + 2  # Room for one count, which is 2**n at most.
    counts = 1
    for step in steps:
        counts += counts << abs(step) * bits
    tail = counts & ((1 << ((total - seen) // 2 + 1) * bits) - 1)  # The far side is just as large.
    return 2 * (tail % ((1 << bits) - 1)) / 2**n  # This remainder is the sum of all counts in the tail.


def sign_flip_interval(values: Sequence[int | Fraction], alpha: float = 0.05) -> Interval:
    """All mean differences that ``sign_flip_exact`` does not reject, so that the two never contradict each other.

    If all values are the same, the interval has no width. That means that nothing varied, not
    that the mean is certain. With five values or fewer, nothing can be excluded.
    """
    parts = [Fraction(value) for value in values]
    if 2 / 2 ** len(parts) > alpha:
        return Interval(-1.0, 1.0)
    return Interval(float(_lowest(parts, alpha)), -float(_lowest([-part for part in parts], alpha)))


def _lowest(parts: Sequence[Fraction], alpha: float) -> Fraction:
    """The lower end, exactly. The test changes its mind only at values that are the mean of some of the parts."""
    def holds(mean: Fraction) -> bool:
        return sign_flip_exact(part - mean for part in parts) > alpha

    n, unit = len(parts), math.lcm(*(part.denominator for part in parts))
    grid = range(int(min(parts) * unit * n), int(sum(parts) * unit) + 1)  # In steps of a mean of all parts.
    top = grid[bisect_left(grid, True, key=lambda step: holds(Fraction(step, n * unit)))]
    # A mean of fewer parts can lie between two steps, at most one for each number of parts.
    means = sorted({Fraction(top * size // n, size * unit) for size in range(1, n + 1)})
    return means[bisect_left(means, True, key=holds)]


def holm(p_values: Mapping[str, float]) -> dict[str, float]:
    """Holm's step-down adjustment. Controls the chance of any false claim among the tests."""
    adjusted: dict[str, float] = {}
    highest = 0.0
    for position, name in enumerate(sorted(p_values, key=lambda key: (p_values[key], key))):
        highest = max(highest, min(1.0, (len(p_values) - position) * p_values[name]))
        adjusted[name] = highest
    return adjusted


# Clustered means -----------------------------------------------------------------------------

Clusters = Mapping[Hashable, Sequence[float]]


def micro(clusters: Clusters) -> float:
    """Mean over all values."""
    values = [v for members in clusters.values() for v in members]
    return sum(values) / len(values)


def macro(clusters: Clusters) -> float:
    """Mean over clusters, so that each family counts the same however often it ran."""
    means = [sum(members) / len(members) for members in clusters.values() if members]
    return sum(means) / len(means)


def cluster_bootstrap(clusters: Clusters, *, seed: int, draws: int = 10_000, average=micro) -> Interval:
    """95 percent percentile interval from resampling whole clusters with replacement."""
    members = [list(values) for _, values in sorted(clusters.items(), key=lambda item: str(item[0])) if values]
    if not members:
        raise ValueError("no data")
    rng = random.Random(seed)
    results = sorted(average(dict(enumerate(rng.choices(members, k=len(members))))) for _ in range(draws))
    return Interval(results[round(0.025 * (draws - 1))], results[round(0.975 * (draws - 1))])


# Power ---------------------------------------------------------------------------------------


def smallest_detectable_lift(weights: Sequence[Fraction], loss: float, *, seed: int, power: float = 0.8,
                             alpha: float = 0.05, draws: int = 1_000) -> float | None:
    """The smallest lift, in whole points, that ``sign_flip_exact`` finds in this share of simulated experiments.

    Every pair keeps its weight and is drawn on its own: only the second branch succeeds with chance
    ``loss`` + lift, only the first one with chance ``loss``. That pairs of one family resemble each
    other is left out, so this is a best case.
    """
    rng = random.Random(seed)
    experiments = [[rng.random() for _ in weights] for _ in range(draws)]  # The same ones for every lift.

    def enough(points: int) -> bool:
        gain = loss + points / 100
        found = 0
        for chances in experiments:
            changes = [weight if chance < gain else -weight
                       for weight, chance in zip(weights, chances, strict=True) if chance < gain + loss]
            found += sign_flip_exact(changes) <= alpha
        return found >= power * draws

    highest = int(100 * (1 - 2 * loss))
    low, high = 0, 1
    while not enough(min(high, highest)):
        if high >= highest:
            return None
        low, high = high, 2 * high
    high = min(high, highest)
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (low, middle) if enough(middle) else (middle, high)
    return high / 100


def pairs_needed(lift: float, loss: float, power: float = 0.8, alpha: float = 0.05) -> float:
    """Independent pairs that McNemar's test needs to find this lift, by the normal approximation (Connor, 1987)."""
    discordant = 2 * loss + lift
    limit, reach = NormalDist().inv_cdf(1 - alpha / 2), NormalDist().inv_cdf(power)
    return (limit * math.sqrt(discordant) + reach * math.sqrt(discordant - lift**2))**2 / lift**2


def detectable_lift(pairs: int, loss: float, power: float = 0.8, alpha: float = 0.05) -> float | None:
    """Like ``smallest_detectable_lift`` for pairs of equal weight, but by a formula, for any number of pairs."""
    low, high = 0.0, 1 - 2 * loss
    if high <= 0 or pairs_needed(high, loss, power, alpha) > pairs:
        return None
    for _ in range(60):
        middle = (low + high) / 2
        low, high = (low, middle) if pairs_needed(middle, loss, power, alpha) <= pairs else (middle, high)
    return high


def cohen_kappa(first: Sequence[Hashable], second: Sequence[Hashable]) -> float:
    """Agreement of two raters beyond chance."""
    if len(first) != len(second) or not first:
        raise ValueError("two equally long, non-empty lists are needed")
    n = len(first)
    agreed = sum(a == b for a, b in zip(first, second, strict=True)) / n
    chance = sum(first.count(x) * second.count(x) for x in set(first) | set(second)) / n**2
    return 1.0 if chance == 1 else (agreed - chance) / (1 - chance)
