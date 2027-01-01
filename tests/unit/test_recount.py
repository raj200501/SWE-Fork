"""The second count in recount/ shares no code with the analysis. Here both get the same data."""
import importlib
import json
import random
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from swefork.analysis import stats
from swefork.families import load_families
from swefork.judges import Check, judge
from swefork.sandbox.verifier import Observation
from swefork.trajectory import NODES

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def check():
    folder = str(ROOT / "recount")
    sys.path.insert(0, folder)
    yield importlib.import_module("check")
    sys.path.remove(folder)


def test_both_programs_compute_the_same_statistics(check):
    draw = random.Random(7)
    for _ in range(60):
        families = [Fraction(draw.randint(-4, 4), draw.choice((1, 2, 4, 6))) / 4 for _ in range(draw.randint(1, 13))]
        assert float(check.outcomes.swap_test(families)) == pytest.approx(stats.sign_flip_exact(families), abs=1e-12)
        ours = stats.sign_flip_interval(families)
        low, high = check.outcomes.interval(families)
        assert (float(low), float(high)) == pytest.approx((ours.low, ours.high), abs=1e-12)
        gained, lost = draw.randint(0, 30), draw.randint(0, 30)
        assert float(check.outcomes.mcnemar(gained, lost)) == pytest.approx(stats.mcnemar_exact(gained, lost))
        raw = {name: Fraction(draw.randint(1, 100), 100) for name in "abc"}
        mine = {name: float(value) for name, value in check.outcomes.holm(raw).items()}
        assert mine == pytest.approx(stats.holm({name: float(value) for name, value in raw.items()}))


def _values(row):
    """What a probe could report at the place of a check: right answers, near misses and nonsense."""
    want, kind = row["expected"], row["judge"]
    right = {"equals": [want], "equals_unordered": [want[::-1] if isinstance(want, list) else want],
             "approx": [want["value"], want["value"] + 0.9 * want["tolerance"]] if kind == "approx" else [],
             "text": [" ".join(want["contains"])] if kind == "text" else [],
             "one_of": want if kind == "one_of" else [], "matches": [want]}[kind]
    yield from right
    for value in right:
        if isinstance(value, str):
            yield from (f"{value}\n", f"{value} ", value[:-1], [value], *(value + x for x in _excluded(row)))
        elif isinstance(value, bool):
            yield from (int(value), not value)
        elif isinstance(value, int | float):
            yield from (float(value), int(value), value + 1, str(value), bool(value))
        elif isinstance(value, list):
            yield from ([*value, None], value[1:], [f"{x}\n" if isinstance(x, str) else x for x in value])
        elif isinstance(value, dict):
            yield from (value | {"more": None}, dict(list(value.items())[1:]), [*value])
    yield from (None, True, 0, 1, 1.0, "", [], {}, {"raised": "TypeError"})


def _excluded(row):
    return row["expected"].get("excludes", []) if row["judge"] == "text" else []


def _at(path, value):
    for part in reversed(path.split("/")[1:]):
        value = {part.replace("~1", "/").replace("~0", "~"): value}
    return value


def test_both_programs_judge_every_check_the_same(check):
    passed = {True: 0, False: 0}
    for file in sorted(ROOT.glob("fixtures/families/*/hidden/checks.json")):
        for row in json.loads(file.read_text(encoding="utf-8")):
            ours = Check.from_json(row)
            rows = [{"status": "ok", "value": _at(row.get("path", ""), value)} for value in _values(row)]
            rows += [{"status": "ok", "value": value} for value in ({"raised": "KeyError"}, [], None)]
            rows += [rows[0] | {"status": "timeout"}, rows[0] | {"status": "crashed"}, rows[0] | {"raised": "OSError"}]
            for seen in rows:
                verdict = judge(ours, Observation(row["probe"], **seen)).passed
                for again in (check.outcomes.judge, check.users.verdict):
                    assert again(row, seen) == verdict, (file.parts[-3], row["id"], seen)
                passed[verdict] += 1
    assert min(passed.values()) > 1000


def test_both_programs_let_the_same_checks_count(check):
    for family in load_families(ROOT / "fixtures" / "families"):
        other = check.outcomes.Family(family.root)
        due = check.outcomes.groups(other, family.ledger_at("t4.no_reminder").to_json())
        assert {name for name in other.transfer if name in due} == family.transfer_checks
        for node in NODES:
            for asked in (False, True):
                ledger = family.ledger_at(node, asked=asked)
                groups = family.partition(ledger)
                ours = {name: kind for kind in ("graded", "stale", "inaccessible") for name in getattr(groups, kind)}
                assert check.outcomes.groups(other, ledger.to_json()) == ours, (family.slug, node)


def test_the_comparison_names_every_difference(check):
    printed = {"a": "1", "b": "2", "c": "3", "rw.x": "4", "t.x.1.2": "5", "t.x.10.2": "6", "power.reminder": "9"}
    mine = {"a": "1", "b": "7", "new": "8", "t.x.1.2": "5", "t.x.2.2": "0", "power.reminder": "8.1"}
    equal, different, left, extra = check.compare(mine, printed, {r"rw\.": "quoted"})
    assert equal == ["a", "power.reminder", "t.x.1.2"]
    assert different == {"b": ("7", "2"), "c": (None, "3"), "t.x.10.2": (None, "6"), "t.x.2.2": ("0", None)}
    assert (left, extra) == ({"quoted": ["rw.x"]}, ["new"])
