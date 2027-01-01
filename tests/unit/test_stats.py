"""Statistics are checked against published values, brute force and simulation."""
from __future__ import annotations

import itertools
import random
from fractions import Fraction

import pytest

from swefork.analysis.stats import (
    Interval,
    cluster_bootstrap,
    cohen_kappa,
    detectable_lift,
    holm,
    macro,
    mcnemar_exact,
    micro,
    pairs_needed,
    sign_flip_exact,
    sign_flip_interval,
    smallest_detectable_lift,
    wilson,
)


@pytest.mark.parametrize(("k", "n", "low", "high"), [
    # Newcombe (1998), table I, method 3 (Wilson score without continuity correction).
    (81, 263, 0.2553, 0.3662), (15, 148, 0.0624, 0.1605), (0, 20, 0.0000, 0.1611), (1, 29, 0.0061, 0.1718)])
def test_wilson_matches_published_intervals(k, n, low, high):
    got = wilson(k, n)
    assert (round(got.low, 4), round(got.high, 4)) == (low, high)


def test_wilson_edges():
    assert wilson(0, 0) == Interval(0.0, 1.0)
    assert wilson(5, 5).high == 1.0 and wilson(0, 5).low == 0.0


def test_mcnemar_exact():
    assert mcnemar_exact(0, 0) == 1.0 and mcnemar_exact(3, 3) == 1.0
    assert mcnemar_exact(0, 5) == pytest.approx(0.0625) and mcnemar_exact(0, 6) == pytest.approx(0.03125)
    assert mcnemar_exact(1, 57) == pytest.approx(2 * 2.05e-16, rel=0.01)  # One-sided value published in 2612.09551.
    assert mcnemar_exact(4, 11) == mcnemar_exact(11, 4)


def test_sign_flip_equals_brute_force():
    rng = random.Random(3)
    for _ in range(60):
        totals = [Fraction(rng.randint(-4, 4), rng.choice((1, 2, 3, 12))) for _ in range(rng.randint(0, 9))]
        nonzero = [abs(t) for t in totals if t]
        flips = list(itertools.product((1, -1), repeat=len(nonzero)))
        sums = [sum(s * t for s, t in zip(signs, nonzero, strict=True)) for signs in flips]
        extreme = sum(abs(value) >= abs(sum(totals)) for value in sums)
        assert sign_flip_exact(totals) == pytest.approx(extreme / len(flips))


def test_sign_flip_with_single_pairs_is_mcnemar():
    assert sign_flip_exact([1] * 9 + [-1] * 2 + [0] * 7) == pytest.approx(mcnemar_exact(2, 9))


def test_many_pairs_of_one_family_say_nothing_about_other_families():
    assert sign_flip_exact([1] * 12) < 0.001
    assert sign_flip_exact([sum([1] * 12)]) == 1.0


def test_the_interval_holds_exactly_what_the_test_does_not_reject():
    rng = random.Random(4)
    for _ in range(40):
        gains = [Fraction(rng.choice((0, 0, 0, 1, 2, 3, 4, -1)), 4) for _ in range(rng.randint(2, 15))]
        interval = sign_flip_interval(gains)
        assert (sign_flip_exact(gains) > 0.05) == (interval.low <= 0 <= interval.high)
        for edge, step in ((interval.low, -1), (interval.high, 1)):
            inside = Fraction(edge).limit_denominator(20_000)
            assert sign_flip_exact(gain - inside for gain in gains) > 0.05
            assert abs(edge) == 1 or sign_flip_exact(gain - inside - Fraction(step, 1000) for gain in gains) <= 0.05
    assert sign_flip_interval([1] * 5) == Interval(-1.0, 1.0), "five families can never exclude anything"
    assert sign_flip_interval([0] * 20) == Interval(0.0, 0.0)


def test_the_ends_of_the_interval_are_exact():
    rng = random.Random(5)
    for _ in range(60):
        gains = [Fraction(rng.randint(-6, 6), rng.choice((1, 2, 3, 4))) / 6 for _ in range(rng.randint(6, 11))]
        sets = (subset for size in range(1, len(gains) + 1) for subset in itertools.combinations(gains, size))
        means = sorted(sum(subset) / len(subset) for subset in sets)  # Hartigan, 1969: "typical values".
        skipped = 2 ** len(gains) // 40  # A tail of 2.5%. The set of no gains is the one that is missing here.
        assert sign_flip_interval(gains) == Interval(float(means[skipped - 1]), float(means[-skipped]))


def test_holm():
    assert holm({"a": 0.01, "b": 0.04, "c": 0.03}) == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})
    assert holm({"a": 0.9, "b": 0.8}) == {"a": 1.0, "b": 1.0}


def test_micro_and_macro_averages():
    clusters = {"a": [1, 1, 1, 1], "b": [0]}
    assert micro(clusters) == 0.8 and macro(clusters) == 0.5


def test_bootstrap_is_reproducible_and_wider_when_clusters_agree_internally():
    rng = random.Random(1)
    alike = {f: [rng.random() < 0.5] * 8 for f in range(20)}
    mixed = {f: [rng.random() < 0.5 for _ in range(8)] for f in range(20)}
    first, again = (cluster_bootstrap(alike, seed=5, draws=2000) for _ in range(2))
    other = cluster_bootstrap(mixed, seed=5, draws=2000)
    assert first == again and first.high - first.low > other.high - other.low


@pytest.mark.parametrize("pairs", [80, 150])
def test_the_formula_is_close_to_the_simulation(pairs):
    simulated, quick = smallest_detectable_lift([Fraction(1)] * pairs, 0.04, seed=1), detectable_lift(pairs, 0.04)
    assert -0.015 < simulated - quick < 0.04, "the formula is a little optimistic, never much"


def test_pairs_that_count_less_find_less():
    """One model that played once and one that played six times share the weight of a family."""
    even = [Fraction(1)] * 7 * 20
    uneven = [Fraction(1, 2), *[Fraction(1, 12)] * 6] * 20
    assert smallest_detectable_lift(uneven, 0.03, seed=1) > smallest_detectable_lift(even, 0.03, seed=1)


def test_too_few_pairs_find_nothing():
    assert smallest_detectable_lift([Fraction(1)] * 4, 0.05, seed=1) is None
    assert smallest_detectable_lift([Fraction(1)] * 12, 0.02, seed=1) > 0.5


def test_more_pairs_find_smaller_lifts():
    lifts = [detectable_lift(pairs, 0.04) for pairs in (100, 300, 1000, 10_000)]
    assert lifts == sorted(lifts, reverse=True) and lifts[-1] < 0.01
    assert pairs_needed(lifts[1], 0.04) == pytest.approx(300)
    assert detectable_lift(3, 0.04) is None and detectable_lift(100, 0.5) is None


def test_kappa():
    assert cohen_kappa("yyynn", "yyynn") == 1.0
    assert cohen_kappa(["y"] * 20 + ["y"] * 5 + ["n"] * 10 + ["n"] * 15,
                       ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15) == pytest.approx(0.4)
