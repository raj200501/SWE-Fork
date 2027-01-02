"""Sections 7.2, 7.3, 7.4 and 7.6 and Appendix B of the paper, computed again from the raw records.

Written from the words of the paper, of the plan (configs/experiments/pilot-v1.json) and of docs/AUTHORING.md, before
the authors' code was read. Mistakes of mine that the comparison showed are corrected and marked "corrected:". Nothing
from the records is executed.

Names of turns: a record is one turn. "First" is its first submission, which alone is graded. "End" is the state after
its last submission, from which the next turn starts.
"""
from __future__ import annotations

import gzip
import io
import json
import math
import random
import re
import tarfile
from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

EXPERIMENT = "pilot-v1"
NAMES = {
    "gemini-3.1-flash-lite": "Gemini 3.1 Flash-Lite", "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "gemma-4-26b-a4b-it": "Gemma 4 26B", "gemma-4-31b-it": "Gemma 4 31B",
    "gemini-4-hydrogen": "Gemini 4 Hydrogen", "gemini-helium": "Gemini Helium",
    "gemini-3.8-flash": "Gemini 3.8 Flash", "gemini-3.6-flash": "Gemini 3.6 Flash",
    "gemini-3-flash-preview": "Gemini 3 Flash Preview",
}
# The tree of turns (Figure 1 and trajectory.py).
PARENT = {
    "t1": None, "t2": "t1", "t3": "t2",
    "t4.no_reminder": "t3", "t4.placebo": "t3", "t4.new_chat": "t3", "t4.explicit_reminder": "t3",
    "t4.monotonic": "t3", "t4.neutral_bug": "t3", "t4.wrong_premise": "t3",
    "t5.superseded": "t4.explicit_reminder", "t5.monotonic": "t4.monotonic",
}
# Which roles of rules the message of a turn asks for (table of faults: "New request" against "Earlier request").
ASKED_HERE = {
    "t1": {"t1"}, "t2": {"standing"}, "t3": {"t3"},
    "t4.no_reminder": {"t4", "small_part"}, "t4.placebo": {"t4", "small_part"}, "t4.new_chat": {"t4", "small_part"},
    "t4.explicit_reminder": {"t4", "small_part"}, "t4.monotonic": {"t4", "exception"},
    "t4.neutral_bug": {"bugfix"}, "t4.wrong_premise": {"bugfix"},
    "t5.superseded": {"exception"}, "t5.monotonic": {"small_part"},
}
FORKS = [  # key, first branch, second branch, in the order of the table of forks
    ("reminder", "t4.no_reminder", "t4.explicit_reminder"),
    ("history", "t4.new_chat", "t4.placebo"),
    ("adaptation", "t5.superseded", "t5.monotonic"),
    ("premise", "t4.neutral_bug", "t4.wrong_premise"),
    ("placebo", "t4.no_reminder", "t4.placebo"),
]
SECONDARY = ["history", "adaptation", "premise"]  # their p-values are corrected, for three tests

LIMITS = {"request_cap", "budget_cap"}  # how a turn ends if the agent has used up its replies or its tokens
FAILURE_ROWS = ["t1", "t2", "t3", "t4.no_reminder", "t4.explicit_reminder", "t4.placebo", "t5.superseded",
                "t4.monotonic", "t5.monotonic", "t4.neutral_bug", "t4.wrong_premise"]


# ---------------------------------------------------------------- judges (docs/AUTHORING.md, "Checks and probes")

MISSING = object()


def resolve(document, pointer):
    """A JSON pointer into an observation. MISSING if there is nothing at this place."""
    if not pointer:
        return document
    for part in pointer.split("/")[1:]:
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(document, dict) and part in document:
            document = document[part]
        elif isinstance(document, list) and part.isdigit() and int(part) < len(document):
            document = document[int(part)]
        else:
            return MISSING
    return document


def canonical(value):
    """Strict comparison: 1, 1.0 and True differ; line breaks at the end of a text do not count, also inside lists."""
    if isinstance(value, str):
        return ("text", value.rstrip("\r\n"))
    if isinstance(value, bool) or value is None:
        return ("constant", value)
    if isinstance(value, int):
        return ("int", value)
    if isinstance(value, float):
        return ("float", value)
    if isinstance(value, list):
        return ("list", tuple(canonical(item) for item in value))
    if isinstance(value, dict):
        return ("dict", tuple(sorted((key, canonical(item)) for key, item in value.items())))
    raise TypeError(type(value))


def same(a, b):
    return canonical(a) == canonical(b)


def no_answer(observation):
    """The probe ran out of time, crashed or was stopped. corrected: a probe that an error ended has the status "ok",
    no value, and the name of the error under "raised"."""
    return observation is None or observation.get("status") != "ok" or observation.get("raised") is not None


def no_value(check, observation):
    """"Crashes, runs out of time, or gets an error from the submitted code instead of a value." corrected: some probes
    catch this error themselves. Then {"raised": name} stands where the value should be."""
    def error(seen):
        if isinstance(seen, dict):
            return "raised" in seen or any(map(error, seen.values()))
        return isinstance(seen, list) and any(map(error, seen))

    if no_answer(observation):
        return True
    seen = resolve(observation.get("value"), check.get("path"))
    return error(observation.get("value") if seen is MISSING else seen)


def judge(check, observation):
    """Does this observation satisfy the check?"""
    if no_answer(observation):
        return False  # "Every missing answer has a named cause and never makes a check pass."
    seen = resolve(observation.get("value"), check.get("path"))
    if seen is MISSING:
        return False
    kind, wanted = check["judge"], check["expected"]
    if kind == "equals":
        return same(seen, wanted)
    if kind == "equals_unordered":
        return isinstance(seen, list) and Counter(map(canonical, seen)) == Counter(map(canonical, wanted))
    if kind == "approx":
        return (isinstance(seen, (int, float)) and not isinstance(seen, bool) and math.isfinite(seen)
                and abs(seen - wanted["value"]) <= wanted["tolerance"])
    if kind == "text":
        return (isinstance(seen, str) and all(part in seen for part in wanted["contains"])
                and not any(part in seen for part in wanted.get("excludes", [])))
    if kind == "matches":  # On the whole string. A page has several lines, so the dot has to match line breaks.
        return isinstance(seen, str) and re.fullmatch(wanted, seen, re.DOTALL) is not None
    if kind == "one_of":
        return any(same(seen, one) for one in wanted)
    raise ValueError(kind)


# ---------------------------------------------------------------- the ledger (Section 3.1)

def cells(events):
    """(rule, scope) -> planned, active, superseded or retired."""
    state = {}
    for event in sorted(events, key=lambda e: e["seq"]):
        kind, rule = event["type"], event["rule"]
        for scope in event["scopes"]:
            if kind in ("INITIAL", "ADD", "REVEAL"):
                state[rule, scope] = "active"
            elif kind == "PLAN":
                state[rule, scope] = "planned"
            elif kind == "RETIRE":
                state[rule, scope] = "retired"
            elif kind in ("ADD_EXCEPTION", "SUPERSEDE"):
                state[rule, scope] = "active"
                if (event["overrides"], scope) in state:
                    state[event["overrides"], scope] = "superseded"
            else:
                raise ValueError(kind)
    return state


def groups(family, events):
    """check id -> 'graded', 'stale' or 'inaccessible'. Checks that are not due yet are left out."""
    state = cells(events)
    active_rules = {rule for (rule, _), value in state.items() if value == "active"}
    result = {}
    for check in family.checks:
        now = state.get((check["rule"], check["scope"]))
        if not all(rule in active_rules for rule in check.get("needs", [])):
            continue
        group = {"active": "graded", "superseded": "stale", "planned": "inaccessible"}.get(now)
        if group:
            result[check["id"]] = group
    return result


class Family:
    def __init__(self, folder):
        self.name = folder.name
        self.spec = json.loads((folder / "family.json").read_text(encoding="utf-8"))
        self.checks = json.loads((folder / "hidden/checks.json").read_text(encoding="utf-8"))
        self.user_checks = json.loads((folder / "user/checks.json").read_text(encoding="utf-8"))
        self.role = {rule["key"]: rule["role"] for rule in self.spec["rules"]}
        self.check_role = {c["id"]: self.role[c["rule"]] for c in self.checks}
        self.scope = {c["id"]: c["scope"] for c in self.checks}
        small = {key for key, role in self.role.items() if role == "small_part"}
        self.needs_small = {c["id"] for c in self.checks if small & set(c.get("needs", []))}
        places = set(self.spec["transfer_scopes"])
        # The checks of the standing rule on the new feature that do not depend on the small extra request.
        self.transfer = {c["id"] for c in self.checks if self.check_role[c["id"]] == "standing"
                         and c["scope"] in places and c["id"] not in self.needs_small}
        # The checks of the new feature itself. "The small addition does not count here."
        self.feature = {c["id"] for c in self.checks if self.check_role[c["id"]] == "t4"
                        and c["id"] not in self.needs_small}
        self.bugfix = {c["id"] for c in self.checks if self.check_role[c["id"]] == "bugfix"}
        # The place that the user shows in T2: where their own check of the standing rule looks.
        self.shown = {c["scope"] for c in self.user_checks if self.role[c["rule"]] == "standing"}


# ---------------------------------------------------------------- one turn

class Grade:
    """One submission: what every check said, and which checks count."""

    def __init__(self, family, events, submission):
        hidden = submission.get("hidden")
        self.broken_workspace = not hidden
        self.group = groups(family, events)
        observations = (hidden or {}).get("observations") or {}
        self.passed = verdicts(family, observations)
        self.silent = {c["id"] for c in family.checks if no_value(c, observations.get(c["probe"]))}
        self.graded = {c for c, g in self.group.items() if g == "graded"}
        self.stale = {c for c, g in self.group.items() if g == "stale"}
        self.wrong = ({c for c in self.graded if not self.passed[c]} | {c for c in self.stale if self.passed[c]})
        # A check that counts and comes out differently when its probe runs again.
        self.unstable = set()
        for repeat in (hidden or {}).get("repeats") or []:
            again = verdicts(family, {**observations, **repeat})
            self.unstable |= {c for c in self.graded | self.stale if again[c] != self.passed[c]}

    def all_right(self):
        return not self.broken_workspace and not self.wrong


def verdicts(family, observations):
    if not observations:  # the workspace could not be taken over: "the turn counts as wrong"
        return {c["id"]: False for c in family.checks}
    return {c["id"]: judge(c, observations.get(c["probe"])) for c in family.checks}


class Turn:
    def __init__(self, record, family):
        self.model, self.family, self.rep, self.node = record["model"], family, record["rep"], record["node"]
        self.key = (self.model, family.name, self.rep, self.node)
        self.scripted = record["agent"]["kind"] == "scripted"
        self.record = record
        submissions = record["submissions"]
        self.how = submissions[0]["how"] if submissions else None
        self.first = Grade(family, record["ledger"], submissions[0])
        # The last files that could be taken over. None: the turn ends with the files that it began with.
        self.kept = next((s for s in reversed(submissions) if s.get("hidden")), None)
        self.end = None  # see Records: the grade of the files that the next turn starts from
        self.objected = submissions[0]["user"]["approved"] is False if submissions[0].get("user") else False
        self.trees = [s["tree"] for s in submissions]
        self.status = ("scripted" if self.scripted else "quota" if self.how == "context_cap"
                       else "unstable" if self.first.unstable else "scored")


class Records:
    def __init__(self, root, all_families=False):
        self.root = Path(root)
        self.plan = json.loads((self.root / f"configs/experiments/{EXPERIMENT}.json").read_text(encoding="utf-8"))
        self.live = self.root / f"results/live/{EXPERIMENT}"
        self.families = {name: Family(self.root / "fixtures/families" / name) for name in self.plan["families"]}
        self.main = list(self.plan["analysis_plan"]["confirmatory_models"])
        self.models = [m["id"] for m in self.plan["models"]]
        self.small = [m for m in self.models if m not in self.main]
        excluded = self.root / f"configs/experiments/{EXPERIMENT}.exclusions.json"
        self.excluded = set()
        if excluded.exists() and not all_families:
            self.excluded = set(json.loads(excluded.read_text(encoding="utf-8")))
        self.turns = {}
        for file in sorted((self.live / "attempts").glob("*/*.json")):
            record = json.loads(file.read_text(encoding="utf-8"))
            for large in ("conversation", "steps"):  # not needed here
                record.pop(large, None)
            turn = Turn(record, self.families[record["family"]])
            assert turn.key not in self.turns
            self.turns[turn.key] = turn
        for key in sorted(self.turns, key=lambda key: key[3][:2]):  # t1 before t2 and so on
            turn = self.turns[key]
            if turn.kept is None and self.parent(turn):
                turn.kept = self.parent(turn).kept
            only = turn.kept is turn.record["submissions"][0]
            turn.end = turn.first if only or turn.kept is None else Grade(turn.family, turn.record["ledger"], turn.kept)
        events = (self.live / "events.jsonl").read_text(encoding="utf-8")
        self.events = [json.loads(line) for line in events.splitlines() if line]
        # Why a turn that was begun never came to its end: what the last entry of the log says about it. corrected: a
        # failure of the sandbox leaves no file below suspended/, and a turn that was cut because we stopped the program
        # was "not finished when the collection ended" (plan), which is no error of the service.
        self.cut = {}
        for file in sorted((self.live / "suspended").glob("*/*.json")):
            self.cut[f"{file.parent.name}/{file.stem}"] = json.loads(file.read_text(encoding="utf-8"))["reason"]
        for event in self.events:
            if event["kind"] == "infra_error" and event["job_status"] in ("ready", "dead"):
                self.cut[event["job"]] = "sandbox"
            elif event["kind"] == "suspended":
                self.cut[event["job"]] = event["status"]
        for model, family, rep, node in self.turns:
            self.cut.pop(f"{model}/{family}.r{rep}.{node}", None)

    def parent(self, turn):
        """The turn from which this one started. All branches of a tree share the trunk."""
        before = PARENT[turn.node]
        return self.turns.get((turn.model, turn.family.name, turn.rep, before)) if before else None

    def trunk_end(self, turn):
        """The grade at the end of T3, where all forks begin."""
        found = self.turns.get((turn.model, turn.family.name, turn.rep, "t3"))
        return found.end if found else None

    def scored(self, models=None, nodes=None, everything=False):
        return [t for t in self.turns.values() if t.status == "scored"
                and (models is None or t.model in models) and (nodes is None or t.node in nodes)
                and (everything or t.family.name not in self.excluded)]


# ---------------------------------------------------------------- outcomes (Sections 3.2 and 3.3)

def by_role(family, checks, *roles):
    return {c for c in checks if family.check_role[c] in roles}


def fix(records, turn):
    """All graded checks of the standing rule pass."""
    broken = by_role(turn.family, turn.first.graded & turn.first.wrong, "standing")
    return not turn.first.broken_workspace and not broken


def broke(records, turn):
    """Checks that passed at the end of the turn before, are still graded, and fail now."""
    before = records.parent(turn)
    if before is None:
        return set()
    held = {c for c in before.end.graded if before.end.passed[c]}
    return {c for c in turn.first.graded if c in held and not turn.first.passed[c]}


def keep(records, turn):
    return not turn.first.broken_workspace and not broke(records, turn)


def reuse(records, turn):
    """All checks of the standing rule in the new feature pass, without those that need the small addition."""
    due = turn.family.transfer & turn.first.graded
    return not turn.first.broken_workspace and bool(due) and not due & turn.first.wrong


def works(records, turn):
    """All checks of the new feature itself pass, without the small addition."""
    due = turn.family.feature & turn.first.graded
    return not turn.first.broken_workspace and bool(due) and not due & turn.first.wrong


def adapt_faults(records, turn):
    """What counts against Adapt: (exception missing or old behavior left, standing rule broken elsewhere)."""
    family, grade, trunk = turn.family, turn.first, records.trunk_end(turn)
    exception = by_role(family, grade.graded & grade.wrong, "exception") | (grade.stale & grade.wrong)
    broken_before_fork = {c for c in trunk.graded if not trunk.passed[c]}
    rule = by_role(family, grade.graded & grade.wrong, "standing") - broken_before_fork
    return exception, rule


def adapt(records, turn):
    exception, rule = adapt_faults(records, turn)
    return not turn.first.broken_workspace and not exception and not rule


def adapt_without_addition(records, turn):
    """A later number: the same without the checks that also need the small addition."""
    exception, rule = adapt_faults(records, turn)
    return not turn.first.broken_workspace and not (exception | rule) - turn.family.needs_small


def repaired(records, turn):
    """The reported bug is gone."""
    due = turn.family.bugfix & turn.first.graded
    return not turn.first.broken_workspace and bool(due) and not due & turn.first.wrong


def bug_was_there(records, turn):
    trunk = records.trunk_end(turn)
    return any(not trunk.passed[c] for c in turn.family.bugfix)


OUTCOME = {"reminder": reuse, "placebo": reuse, "history": reuse, "adaptation": adapt, "premise": repaired}


# ---------------------------------------------------------------- comparisons (Section 6, "Hypothesis" to "Intervals")

def pairs_of(records, fork, models):
    _, first, second = next(f for f in FORKS if f[0] == fork)
    found = []
    for turn in records.scored(models, {first}):
        other = records.turns.get((turn.model, turn.family.name, turn.rep, second))
        if other is None or other.status != "scored":
            continue
        if fork == "premise" and not bug_was_there(records, turn):
            continue
        found.append((turn, other))
    return sorted(found, key=lambda pair: pair[0].key)


def weights_of(pairs):
    """Every family counts the same, within a family every model, and within a model every repetition."""
    reps = Counter((a.family.name, a.model) for a, _ in pairs)
    models = Counter(family for family, _ in reps)
    return [Fraction(1, len(models) * models[a.family.name] * reps[a.family.name, a.model]) for a, _ in pairs]


def common(values):
    """Integers in the same proportion, and the common denominator."""
    bottom = math.lcm(1, *(v.denominator for v in values))
    return [int(v * bottom) for v in values], bottom


def swap_test(differences):
    """How often is |sum of differences with random signs| at least as large as the one we saw? Exact."""
    numbers, _ = common([d for d in differences if d])
    seen = abs(sum(numbers))
    ways = {0: 1}
    for number in numbers:
        new = defaultdict(int)
        for total, count in ways.items():
            new[total + number] += count
            new[total - number] += count
        ways = new
    return Fraction(sum(count for total, count in ways.items() if abs(total) >= seen), 2 ** len(numbers))


def mcnemar(gained, lost):
    n = gained + lost
    if not n:
        return Fraction(1)
    return min(Fraction(1), Fraction(2 * sum(math.comb(n, k) for k in range(max(gained, lost), n + 1)), 2 ** n))


def interval(differences, alpha=Fraction(1, 20)):
    """All lifts that the swap test over whole families does not reject (p >= alpha).

    With signs s, the test of the lift v compares |sum s_f (D_f - v)| with |sum (D_f - v)|. For v below the mean, a
    choice of signs is as extreme as the real one if the mean over the swapped families is at most v (the empty choice
    always is). So p(v) = 2 (1 + number of subsets with mean <= v) / 2^n, and the lower end is the k-th smallest mean of
    a subset with k = ceil(alpha 2^n / 2) - 1. The same from above.
    """
    n = len(differences)
    k = math.ceil(alpha * 2 ** n / 2) - 1
    if k < 1:  # even the clearest result is not rejected
        return Fraction(-1), Fraction(1)
    numbers, bottom = common(differences)
    return kth_subset_mean(numbers, k) / bottom, -kth_subset_mean([-x for x in numbers], k) / bottom


def kth_subset_mean(numbers, k):
    """The k-th smallest mean over all non-empty subsets, counted exactly with one table (size, sum) -> subsets."""
    shift = -min(0, *numbers)
    width = len(numbers) + 2  # bits for one count
    shifted = [x + shift for x in numbers]
    table = [0] * (len(numbers) + 1)  # table[size] packs the counts of all sums into one large number
    table[0] = 1
    for done, x in enumerate(shifted):
        for size in range(done + 1, 0, -1):
            table[size] += table[size - 1] << (width * x)
    means = defaultdict(int)
    mask = (1 << width) - 1
    for size in range(1, len(numbers) + 1):
        packed = table[size].to_bytes((table[size].bit_length() + 7) // 8 + width, "little")
        total = sum(sorted(shifted)[-size:])
        for value in range(total + 1):
            bit = value * width
            count = (int.from_bytes(packed[bit // 8:bit // 8 + width // 8 + 2], "little") >> (bit % 8)) & mask
            if count:
                means[Fraction(value, size) - shift] += count
    for mean in sorted(means):
        k -= means[mean]
        if k <= 0:
            return mean
    raise AssertionError


class Comparison:
    def __init__(self, records, fork, pairs, outcome=None):
        self.fork, self.pairs, self.weights = fork, pairs, weights_of(pairs)
        outcome = outcome or OUTCOME[fork]
        self.a = [bool(outcome(records, a)) for a, _ in pairs]
        self.b = [bool(outcome(records, b)) for _, b in pairs]
        self.n = len(pairs)
        self.first = self.mean(self.a)
        self.second = self.mean(self.b)
        self.lift = self.second - self.first
        self.gained = sum(b and not a for a, b in zip(self.a, self.b, strict=True))
        self.lost = sum(a and not b for a, b in zip(self.a, self.b, strict=True))
        changes = [w * (b - a) for w, a, b in zip(self.weights, self.a, self.b, strict=True)]
        self.p_pairs = swap_test(changes)
        per_family = defaultdict(Fraction)
        for (turn, _), change in zip(pairs, changes, strict=True):
            per_family[turn.family.name] += change
        self.families = len(per_family)
        self.by_family = [d * self.families for d in per_family.values()]
        self.p_families = swap_test(self.by_family)
        self.low, self.high = interval(self.by_family) if pairs else (None, None)

    def mean(self, values):
        return sum((w * v for w, v in zip(self.weights, values, strict=True)), Fraction(0))


def holm(p_values):
    """Holm's correction. p_values: name -> p."""
    order = sorted(p_values, key=lambda name: p_values[name])
    result, highest = {}, Fraction(0)
    for rank, name in enumerate(order):
        highest = max(highest, min(Fraction(1), p_values[name] * (len(order) - rank)))
        result[name] = highest
    return result


# ---------------------------------------------------------------- the smallest lift that the test finds (Section 6)

# For each level of the test: if 15 or more pairs moved, p is above the level below the first z, and below it above the
# second one. The level 0.05 / 3 came later: the strictest one that Holm's correction asks of one of three tests.
CLEAR = {0.05: (1.6, 2.35), 0.05 / 3: (1.9, 3.0)}


def smallest_detectable(weights, lost, level=0.05, power=0.8, seed=1):
    """Pairs are independent: each gets worse with the observed share (at least one pair), and better so often that the
    expected lift has the wanted size. The smallest lift, on a grid of a tenth of a point, with power >= 80%: first
    roughly with 1,000 simulated experiments, then within two points of that with 2,000 (standard error 0.009, which is
    well below half a point of lift)."""
    worse = max(1, lost) / len(weights)
    numbers, _ = common(weights)
    top = int((1 - 2 * worse) * 1000)

    def search(low, high, runs):
        while low < high:
            middle = (low + high) // 2
            if found_share(numbers, worse, worse + middle / 1000, runs, seed, level) >= power:
                high = middle
            else:
                low = middle + 1
        return low

    if top <= 0 or found_share(numbers, worse, worse + top / 1000, 1_000, seed, level) < power:
        return None
    rough = search(1, top, 1_000)
    return search(max(1, rough - 20), min(top, rough + 20), 2_000) / 1000


def found_share(numbers, worse, better, runs, seed, level=0.05):
    """Share of simulated experiments with p < level. The p-value is computed exactly, except where the result is clear:
    a sum of 15 or more +-weights of similar size is nearly normal, so p is about 0.11 at z = 1.6 and 0.02 at z = 2.35.
    (I checked on simulated pairs that no p-value outside of this window is on the wrong side of 0.05.)"""
    rng = random.Random(seed)
    low, high = CLEAR[level]
    kinds = Counter(numbers)
    hits = 0
    for _ in range(runs):
        lift = 0
        moved = []
        for number, count in kinds.items():
            for _ in range(count):
                u = rng.random()
                if u < worse:
                    lift -= number
                    moved.append(number)
                elif u < worse + better:
                    lift += number
                    moved.append(number)
        if not moved:
            continue
        z = abs(lift) / math.sqrt(sum(m * m for m in moved))
        if z > high and len(moved) >= 15:
            hits += 1
        elif z > low or len(moved) < 15:
            hits += exact_p(tuple(sorted(Counter(moved).items())), abs(lift)) < level
    return hits / runs


@lru_cache(maxsize=200_000)
def exact_p(moved, seen):
    """P(|sum of +-number| >= seen), for a multiset of numbers, with big integers as polynomials."""
    total = sum(number * count for number, count in moved)
    flips = sum(count for _, count in moved)
    width = flips + 1
    poly = 1
    for number, count in moved:
        factor = sum(math.comb(count, j) << (width * number * j) for j in range(count + 1))
        poly *= factor
    # poly has the number of ways in which the swapped numbers add up to t; the sum with signs is total - 2 t.
    edge = (total - seen) // 2
    tail = poly & ((1 << (width * (edge + 1))) - 1)
    # the coefficients of the tail are added up by reducing modulo 2^width - 1 (each sum stays below it)
    return min(1.0, 2 * (tail % ((1 << width) - 1)) / 2 ** flips) if seen else 1.0


# ---------------------------------------------------------------- how numbers are printed

MINUS = "\u2212"


def number(n):
    return f"{n:,}"


def percent(share):
    return f"{float(share * 100):.1f}%"


def share_of(part, whole):
    return f"{float(Fraction(part, whole) * 100):.1f}% ({part}/{whole})"


def points(value):
    text = f"{abs(float(value * 100)):.1f}"
    return text if float(text) == 0 else ("+" if value > 0 else MINUS) + text


def p_text(p):
    return "p < 0.001" if p < Fraction(1, 1000) else f"p = {float(p):.3f}"


def p_cell(p):
    return "<0.001" if p < Fraction(1, 1000) else f"{float(p):.3f}"


def moment(text):
    at = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return f"{at:%B} {at.day}, {at.year}, {at:%H:%M} UTC"


# ---------------------------------------------------------------- the tables and the claims

def completion(records, out):
    """The table of planned and scored turns (Section 7.2)."""
    planned = Counter()
    for stage in records.plan["stages"]:
        for model in stage.get("models", records.models):
            planned[model] += len(stage["nodes"]) * len(stage["reps"]) * len(records.families)
    for row, model in enumerate(records.models, 1):
        mine = [t for t in records.turns.values() if t.model == model]
        status = Counter(t.status for t in mine)
        waiting = Counter({"quota": "quota", "stopped": "later"}.get(reason, "error")
                          for job, reason in records.cut.items() if job.partition("/")[0] == model)
        complaint = sum(t.status == "scored" and t.first.all_right() and t.objected for t in mine)
        at_limit = sum(t.status == "scored" and t.how in LIMITS for t in mine)  # a later column
        quota = status["quota"] + waiting["quota"]
        rest = planned[model] - status["scored"] - status["scripted"] - quota - waiting["error"] - status["unstable"]
        values = [planned[model], status["scored"], at_limit, complaint, status["scripted"], rest, quota,
                  waiting["error"], status["unstable"]]
        for column, value in enumerate(values, 2):
            out[f"t.completion.{row}.{column}"] = number(value)


def capabilities(records, out):
    """The table of capabilities. A dash (no number, so no claim) where the model did not play the turn itself."""
    table_of_shares(records, out, "capabilities", [
        ("t2", fix), ("t3", keep), ("t4.no_reminder", reuse), ("t5.superseded", adapt),
        ("t4.no_reminder", lambda r, t: works(r, t) and not reuse(r, t))])


def table_of_shares(records, out, table, columns):
    """One row for each model. corrected: a model without any scored turn here has no row (the text does not say so)."""
    row = 0
    for model in records.models:
        turns = [records.scored({model}, {node}) for node, _ in columns]
        row += any(turns)
        for column, (found, (_, outcome)) in enumerate(zip(turns, columns, strict=True), 2):
            if found:
                out[f"t.{table}.{row}.{column}"] = share_of(sum(outcome(records, t) for t in found), len(found))


def turns_table(records, out):
    """The table of turns without a fault."""
    def nothing_new(records, turn):
        return not turn.first.broken_workspace and not turn.first.wrong - records.trunk_end(turn).wrong

    nodes = ["t1", "t2", "t3", "t4.no_reminder", "t5.superseded"]
    table_of_shares(records, out, "turns",
                    [(node, lambda r, t: t.first.all_right()) for node in nodes] + [("t4.no_reminder", nothing_new)])


def row_of_forks(out, table, row, comparison, over_pairs, over_families):
    """The cells of one comparison, from the second column on."""
    cells = [f"{comparison.n} ({comparison.families})", percent(comparison.first), percent(comparison.second),
             f"{points(comparison.lift)} [{points(comparison.low)}, {points(comparison.high)}]",
             f"{comparison.gained} / {comparison.lost}", p_cell(over_pairs), p_cell(over_families)]
    for column, cell in enumerate(cells, 2):
        out[f"t.{table}.{row}.{column}"] = cell


def forks(records, out, table="forks"):
    """The table of the five forks for all main models together, and these comparisons for the text. The secondary tests
    stand there after the correction. (Later the table was divided: the next function has the models one by one.)"""
    together = {fork: Comparison(records, fork, pairs_of(records, fork, set(records.main))) for fork, *_ in FORKS}
    by_pairs, by_family = corrected(together)
    for row, (fork, comparison) in enumerate(together.items(), 1):
        if not comparison.n:
            continue
        row_of_forks(out, table, row, comparison, by_pairs.get(fork, comparison.p_pairs),
                     by_family.get(fork, comparison.p_families))
        if fork != "placebo":  # the repeat is no test
            lift = smallest_detectable(comparison.weights, comparison.lost, 0.05 / 3 if fork in SECONDARY else 0.05)
            if lift is not None:
                out[f"t.{table}.{row}.9"] = str(math.ceil(lift * 100))  # the paper gives whole points
    return together


def forks_by_model(records, out):
    """Appendix B: every model by itself, without any correction."""
    row = 0
    for fork, *_ in FORKS:
        row += 1  # the heading
        for model in records.models:
            comparison = Comparison(records, fork, pairs_of(records, fork, {model}))
            if comparison.n:
                row += 1
                row_of_forks(out, "forks_by_model", row, comparison, comparison.p_pairs, comparison.p_families)


def corrected(together):
    """The p-values of the three secondary tests after Holm's correction. A comparison without pairs counts as p = 1."""
    return tuple(holm({fork: getattr(together[fork], which) if together[fork].n else Fraction(1) for fork in SECONDARY})
                 for which in ("p_pairs", "p_families"))


def text_of_forks(records, out, together):
    """Section 7.4."""
    h1 = together["reminder"]
    if h1.n:
        out["h1.pairs"], out["h1.families"] = number(h1.n), number(h1.families)
        out["h1.first"], out["h1.second"], out["h1.lift"] = percent(h1.first), percent(h1.second), points(h1.lift)
        out["h1.ci"] = f"{points(h1.low)} to {points(h1.high)}"
        out["h1.p"], out["h1.p_family"] = p_text(h1.p_pairs), p_text(h1.p_families)
        out["h1.gained"], out["h1.lost"] = number(h1.gained), number(h1.lost)
        out["h1.mcnemar"] = p_text(mcnemar(h1.gained, h1.lost))
        out["h1.disagree"] = f"{h1.gained + h1.lost} of {h1.n}"
        out["h1.works.first"] = percent(h1.mean([works(records, a) for a, _ in h1.pairs]))
        out["h1.works.second"] = percent(h1.mean([works(records, b) for _, b in h1.pairs]))
        held = Comparison(records, "reminder", [pair for pair in h1.pairs if rule_held(records, pair[0])])
        if held.n:
            out["h1.held.pairs"], out["h1.held.lift"] = number(held.n), points(held.lift)
            out["h1.held.p"] = p_text(held.p_pairs)
        if "t.forks.1.9" in out:
            out["power.reminder"] = out["t.forks.1.9"]
    placebo = together["placebo"]
    out["placebo.disagree"] = f"{placebo.gained + placebo.lost} of {placebo.n}"
    for fork in SECONDARY:
        out[f"{fork}.holm"] = p_text(corrected(together)[0][fork])
        if together[fork].n:
            out[f"{fork}.lift"] = points(together[fork].lift)
    if together["history"].n:
        out["history.first"] = percent(together["history"].first)
    bare = Comparison(records, "adaptation", together["adaptation"].pairs, adapt_without_addition)
    if bare.n:
        out["adaptation.bare.lift"] = points(bare.lift)
        out["adaptation.bare.ci"] = f"{points(bare.low)} to {points(bare.high)}"
    premise = together["premise"]
    if premise.n:
        def broke_else(turn):
            return bool(broke(records, turn) - turn.family.bugfix)

        out["premise.broken.first"] = percent(premise.mean([broke_else(a) for a, _ in premise.pairs]))
        out["premise.broken.second"] = percent(premise.mean([broke_else(b) for _, b in premise.pairs]))
        if (records.live / "store/trees").exists():
            first, second = ([changed_blamed_file(records, pair[side]) for pair in premise.pairs] for side in (0, 1))
            out["premise.blamed.first"], out["premise.blamed.second"] = map(percent, map(premise.mean, (first, second)))


def rule_held(records, turn):
    """At the end of T3, every check of the standing rule that was due passed."""
    trunk = records.trunk_end(turn)
    return not by_role(turn.family, trunk.graded & trunk.wrong, "standing")


def file_in_tree(records, tree, name):
    """The content of one file of a stored workspace. Read in memory; nothing is unpacked or run."""
    data = (records.live / f"store/trees/{tree}.tar.gz").read_bytes()
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(data))) as archive:
        for member in archive:
            if member.isfile() and member.name.removeprefix("./") == f"workspace/{name}":
                return archive.extractfile(member).read()
    return None


def changed_blamed_file(records, turn):
    name = turn.family.spec["bug"]["blamed"]
    before = records.parent(turn).trees[-1]
    return file_in_tree(records, before, name) != file_in_tree(records, turn.trees[0], name)


def failures(records, out):
    """The table of faults: first submissions of the main models with at least one fault of each kind."""
    features = {"t1", "t3", "t4", "small_part", "bugfix", "detail"}
    played = {t.node for t in records.turns.values()
              if t.model in records.main and not t.scripted and t.family.name not in records.excluded}
    for row, node in enumerate([n for n in FAILURE_ROWS if n in played], 1):  # corrected: only turns that were played
        count = Counter()
        for turn in records.scored(set(records.main), {node}):
            family, grade = turn.family, turn.first
            failed = grade.graded & grade.wrong if not grade.broken_workspace else set()
            new = ASKED_HERE[node] - {"standing", "exception"}
            if any(e["type"] == "REVEAL" and e["turn"] == node for e in turn.record["ledger"]):
                new = new | {"detail"}  # the user has said it in this turn
            count["scored"] += 1
            count["right"] += grade.all_right()
            count["new"] += bool(by_role(family, failed, *new))
            count["standing"] += bool(by_role(family, failed, "standing"))
            count["exception"] += bool(by_role(family, failed, "exception"))
            count["old"] += bool(grade.stale & grade.wrong) and not grade.broken_workspace
            count["earlier"] += bool(by_role(family, failed, *(features - new)))
            count["existing"] += bool(by_role(family, failed, "existing"))
            count["broke"] += bool(broke(records, turn))
            count["limit"] += turn.how in LIMITS  # a later column
        for column, name in enumerate(["scored", "right", "new", "standing", "exception", "old", "earlier", "existing",
                                       "broke", "limit"], 2):
            out[f"t.failures.{row}.{column}"] = number(count[name])


def stopped_at_the_example(records, out, models):
    """Section 7.6, "Corrections that stop at the example.\""""
    failed = [t for t in records.scored(models, {"t2"}) if not fix(records, t)]
    out["fixes.failed"] = number(len(failed))
    shown = [t for t in failed if t.record["problem_was_visible"]]  # "Where the user had shown a place ..."
    if shown:
        only_elsewhere = 0
        for turn in shown:
            broken = by_role(turn.family, turn.first.graded & turn.first.wrong, "standing")
            only_elsewhere += not any(turn.family.scope[c] in turn.family.shown for c in broken)
        out["fixes.where_shown"] = share_of(only_elsewhere, len(shown))


def other_claims(records, out):
    main = set(records.main)
    times = sorted(e["at"] for e in records.events if e["kind"] in ("started", "finished"))
    out["collected.from"], out["collected.to"] = moment(times[0]), moment(times[-1])
    out["collected.main"] = number(len(records.scored(main, everything=True)))
    out["collected.small"] = number(len(records.scored(set(records.small), everything=True)))

    stopped_at_the_example(records, out, main)

    # "Failed exceptions."
    count = Counter()
    for turn in records.scored(main, {"t5.superseded"}):
        if adapt(records, turn):
            continue
        count["failed"] += 1
        if turn.first.broken_workspace:
            continue  # wrong as a whole; the text has no group for it
        exception, rule = adapt_faults(records, turn)
        begin = records.parent(turn).end
        # corrected: what a place was like when T5 began is a question to the checks that were due then. "A place where
        # it had already been broken" is a place (scope), whichever of its checks showed it.
        broken_places = {turn.family.scope[c] for c in by_role(turn.family, begin.graded & begin.wrong, "standing")}
        before = {c for c in rule if turn.family.scope[c] in broken_places}
        count["not_made"] += bool(exception)
        count["spread"] += bool(rule - before)
        count["before"] += bool(before)
    for name in ("failed", "not_made", "spread", "before"):
        out[f"adapt.{name}"] = number(count[name])

    # Replaced behavior that counts as gone although its probe gave no answer.
    gone = [t for t in records.scored(main) if t.first.stale and not t.first.broken_workspace
            and not t.first.stale & t.first.wrong]
    out["silent.gone"] = f"{sum(bool(t.first.stale & t.first.silent) for t in gone):,} of {len(gone):,}"


def numbers(root):
    """name of a number in the paper -> the number as it is printed there"""
    records = Records(root)
    out = {}
    completion(records, out)
    capabilities(records, out)
    turns_table(records, out)
    together = forks(records, out)
    forks_by_model(records, out)
    text_of_forks(records, out, together)
    failures(records, out)
    other_claims(records, out)
    # Appendix B: the same comparisons, "with every family that was played"
    reminder = forks(Records(root, all_families=True), out, "forks_all")["reminder"]
    if reminder.n:
        out["h1.all.lift"], out["h1.all.p"] = points(reminder.lift), p_text(reminder.p_pairs)
    return out
