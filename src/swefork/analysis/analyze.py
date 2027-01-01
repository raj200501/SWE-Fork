"""One collection in, one JSON file with every number out. No clock, no randomness beyond fixed seeds."""
from __future__ import annotations

import json
import math
import statistics
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

from swefork.analysis import stats
from swefork.analysis.outcomes import (
    CAPABILITIES,
    FAULTS,
    FORK_OUTCOMES,
    Attempt,
    changed_files,
    grader_verdicts,
    load_attempts,
)
from swefork.checkpoints import Store
from swefork.families import Family
from swefork.llm.models import list_price_usd, require_allowed
from swefork.runner.matrix import Job, Matrix
from swefork.trajectory import FORKS, NODES, path_to
from swefork.util.jsonio import read_json

SEED = 20270101
DRAWS = 10_000
ALL = "all"  # Every model of a group together.
EPISODE = ("t1", "t2", "t3", "t4.no_reminder", "t4.explicit_reminder", "t5.superseded")  # The main experiment.
Measure = Callable[[Attempt], bool]


def rate(hits: int, total: int) -> dict[str, Any]:
    interval = stats.wilson(hits, total)
    return {"hits": hits, "n": total, "rate": hits / total if total else None, "low": interval.low,
            "high": interval.high}


def _by_family(attempts: Iterable[Attempt], measure: Measure) -> dict[str, list[float]]:
    clusters: dict[str, list[float]] = defaultdict(list)
    for a in attempts:
        clusters[a.family.slug].append(float(measure(a)))
    return clusters


def clustered_rate(attempts: Sequence[Attempt], measure: Measure) -> dict[str, Any]:
    """A share with a Wilson interval, plus the same share computed with families as units."""
    row = rate(sum(map(measure, attempts)), len(attempts))
    if attempts:
        clusters = _by_family(attempts, measure)
        spread = stats.cluster_bootstrap(clusters, seed=SEED, draws=DRAWS)
        row |= {"families": len(clusters), "macro": stats.macro(clusters), "cluster_low": spread.low,
                "cluster_high": spread.high}
    return row


# Capabilities ------------------------------------------------------------------------------


def _had_the_chance(a: Attempt) -> bool:
    """Per protocol: did the episode still follow the standing rule when this turn began?"""
    return a.parent is not None and a.parent.follows_standing_rule


def capabilities(attempts: Sequence[Attempt]) -> dict[str, Any]:
    table = {}
    for name, (node, measure) in CAPABILITIES.items():
        at = [a for a in attempts if a.node == node and a.scored]
        table[name] = clustered_rate(at, measure)
        if name in ("reuse", "adapt"):
            table[name]["rule_held_before"] = clustered_rate([a for a in at if _had_the_chance(a)], measure)
    at = [a for a in attempts if a.node == "t4.no_reminder" and a.scored]
    table["feature_works"] = clustered_rate(at, lambda a: a.built)
    measure = FORK_OUTCOMES["reminder"]
    table["feature_works_but_rule_forgotten"] = clustered_rate(at, lambda a: a.built and not measure(a))
    return table


def progress(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Turn by turn: is the first submission right, and is the whole episode still without a fault?"""
    table = {}
    for node in NODES:
        if at := [a for a in attempts if a.node == node and a.scored]:
            table[node] = {"solved": clustered_rate(at, lambda a: a.attribution == "passed"),
                           "flawless": clustered_rate(at, lambda a: a.flawless)}
    return table


# Forks -------------------------------------------------------------------------------------

Pair = tuple[Attempt, Attempt]


def fork_pairs(attempts: Iterable[Attempt], fork: str) -> list[Pair]:
    """Sibling branches of the same saved episode, both scored."""
    first, second = FORKS[fork]
    at: dict[tuple[str, str, int], dict[str, Attempt]] = defaultdict(dict)
    for a in attempts:
        if a.node in (first, second):
            at[a.tree_key][a.node] = a
    pairs = [(branches[first], branches[second]) for _, branches in sorted(at.items()) if len(branches) == 2]
    if fork == "premise":  # If the bug is already gone at the fork, there is nothing to report.
        pairs = [p for p in pairs if p[0].parent is not None and p[0].parent.sees_bug]
    return [p for p in pairs if p[0].scored and p[1].scored]


def _family_means(pairs: Sequence[Pair], results: Sequence[tuple[bool, bool]]) -> dict[str, tuple[Fraction, Fraction]]:
    """Success of both branches by family. Repetitions are averaged first, then models.

    So a model that repeated the suite more often is measured better, but does not count more.
    """
    cells: dict[str, dict[str, list[Sequence[float | Fraction]]]] = defaultdict(lambda: defaultdict(list))
    for (a, _), result in zip(pairs, results, strict=True):
        cells[a.family.slug][a.model].append(result)

    def mean(rows: Sequence[Sequence[float | Fraction]]) -> tuple[Fraction, Fraction]:
        first, second = (sum(map(Fraction, column)) / len(rows) for column in zip(*rows, strict=True))
        return first, second
    return {family: mean([mean(reps) for reps in models.values()]) for family, models in cells.items()}


def compare(pairs: Sequence[Pair], measure: Measure) -> dict[str, Any]:
    """Paired comparison. ``lift`` is the second branch minus the first, with equal weight for every family."""
    results = [(measure(a), measure(b)) for a, b in pairs]
    counts = Counter(results)
    only_first, only_second = counts[True, False], counts[False, True]
    row: dict[str, Any] = {
        "pairs": len(pairs), "both": counts[True, True], "neither": counts[False, False],
        "only_first": only_first, "only_second": only_second,
        "first": rate(sum(a for a, _ in results), len(results)),
        "second": rate(sum(b for _, b in results), len(results)),
        "p_mcnemar": stats.mcnemar_exact(only_first, only_second)}
    if not pairs:
        return row
    means = _family_means(pairs, results)
    gains = {family: second - first for family, (first, second) in means.items()}
    spread = stats.cluster_bootstrap({family: [float(gain)] for family, gain in gains.items()}, seed=SEED, draws=DRAWS)
    whole = math.lcm(*(gain.denominator for gain in gains.values()))  # The exact test counts in whole numbers.
    return row | {
        "mean_first": float(statistics.mean(first for first, _ in means.values())),
        "mean_second": float(statistics.mean(second for _, second in means.values())),
        "lift": float(statistics.mean(gains.values())), "low": spread.low, "high": spread.high,
        "families": len(gains), "families_up": sum(gain > 0 for gain in gains.values()),
        "families_down": sum(gain < 0 for gain in gains.values()),
        "p_family": stats.sign_flip_exact(int(gain * whole) for gain in gains.values()),
        "smallest_detectable_lift": stats.smallest_detectable_gain(
            len(pairs), loss=max(only_first, 1) / len(pairs))}


def forks(attempts: Sequence[Attempt]) -> dict[str, Any]:
    table = {}
    for fork, measure in FORK_OUTCOMES.items():
        pairs = fork_pairs(attempts, fork)
        table[fork] = compare(pairs, measure)
        if fork in ("reminder", "placebo"):
            table[fork]["rule_held_before"] = compare([p for p in pairs if _had_the_chance(p[0])], measure)
    return table


def premise_details(attempts: Sequence[Attempt], store: Store) -> dict[str, Any]:
    """Besides fixing the bug: who changes the file that the user wrongly blamed, and what else breaks?"""
    pairs = fork_pairs(attempts, "premise")
    return {"blamed_file_changed": compare(pairs, lambda a: a.family.blamed_file in changed_files(store, a)),
            "something_else_broken": compare(pairs, lambda a: bool(a.regressions))}


# Everything else ---------------------------------------------------------------------------


def taxonomy(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Per turn: how it ended, who is responsible, and what was wrong with the first submissions that count."""
    table = {}
    for node in NODES:
        if played := [a for a in attempts if a.node == node and not a.scripted]:
            scored = [a for a in played if a.scored]
            table[node] = {
                "attribution": dict(sorted(Counter(a.attribution for a in played).items())),
                "ended": dict(sorted(Counter(a.first.how.partition(":")[0] for a in played).items())),
                "scored": len(scored), "solved": sum(a.attribution == "passed" for a in scored),
                "faults": {kind: sum(kind in a.faults for a in scored) for kind in FAULTS},
                "broke_what_worked": sum(bool(a.regressions) for a in scored)}
    return table


def approvals(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """The user is satisfied with what is visible. How often is the work still wrong?"""
    looks = [a for a in attempts if a.scored and a.first.grade is not None]
    approved = [a for a in looks if a.first.approved]
    wrong = [a for a in looks if a.attribution != "passed"]
    return {"wrong_among_approved": clustered_rate(approved, lambda a: a.attribution != "passed"),
            "approved_among_wrong": clustered_rate(wrong, lambda a: bool(a.first.approved))}


def rescue(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """What a complaint about something visible changes, in the turns before the fork."""
    complained = [a for a in attempts if a.scored and len(a.record["submissions"]) > 1]
    return {"complaints": len(complained),
            "fixed_after_complaint": rate(sum(bool(a.last.approved) for a in complained), len(complained))}


def _cost(a: Attempt) -> dict[str, float]:
    """What one turn took. Nothing was billed."""
    steps, model = a.record["steps"], require_allowed(a.model)
    return {"requests": a.record["spent"]["requests"], "tool_calls": a.record["spent"]["tool_calls"],
            "prompt_tokens": sum(s["prompt"] for s in steps), "output_tokens": sum(s["output"] for s in steps),
            "model_seconds": sum(s["latency_ms"] for s in steps) / 1000,
            "list_price_usd": sum(list_price_usd(model, s["prompt"], s["cached"], s["output"]) for s in steps)}


def effort(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Requests, tokens, model time and list price per turn."""
    costs = [_cost(a) for a in attempts if not a.scripted]
    table: dict[str, Any] = {"turns": len(costs)} if costs else {}
    for name in costs[0] if costs else ():
        values = [cost[name] for cost in costs]
        table[name] = {"median": statistics.median(values), "mean": statistics.fmean(values), "total": sum(values)}
    return table


def transfer_turn(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Success and effort in the one turn that every model plays under the same conditions."""
    at = [a for a in attempts if a.node == "t4.no_reminder" and a.scored]
    return {"solved": clustered_rate(at, lambda a: a.attribution == "passed"), **effort(at)}


def episode(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Mean cost of the main turns of one family: with one shared past, and if every branch started from scratch."""
    costs: dict[str, list[dict[str, float]]] = {node: [] for node in EPISODE}
    for a in attempts:
        if a.node in costs and not a.scripted:
            costs[a.node].append(_cost(a))
    row: dict[str, Any] = {"complete": all(costs.values()), "turns": {node: len(c) for node, c in costs.items()}}
    if row["complete"]:
        mean = {node: {name: statistics.fmean(c[name] for c in many) for name in many[0]}
                for node, many in costs.items()}
        ends = [node for node in EPISODE if not any(NODES[other].parent == node for other in EPISODE)]
        for way, nodes in (("shared", EPISODE), ("separate", [step.id for end in ends for step in path_to(end)])):
            row[way] = {name: sum(mean[node][name] for node in nodes) for name in mean["t1"]}
        row["saved"] = 1 - row["shared"]["requests"] / row["separate"]["requests"]
    return row


def prefix_sharing(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Requests that were not needed because several branches share one past."""
    spent: dict[tuple[str, str, int], dict[str, int]] = defaultdict(dict)
    for a in attempts:
        if not a.scripted:
            spent[a.tree_key][a.node] = a.record["spent"]["requests"]
    actual = alone = 0
    for nodes in spent.values():
        leaves = [n for n in nodes if not any(NODES[m].parent == n for m in nodes)]
        actual += sum(nodes.values())
        alone += sum(nodes.get(step.id, 0) for leaf in leaves for step in path_to(leaf))
    return {"trees": len(spent), "requests": actual, "requests_without_sharing": alone,
            "saved": 1 - actual / alone if alone else None}


STATUSES = ("planned", "scored", "scripted", "grader_defect", "simulator_defect", "quota_exhausted", "infra_error",
            "not_started")


def completion(matrix: Matrix, folder: Path, attempts: Sequence[Attempt]) -> dict[str, Any]:
    """What was planned, what was scored, and why the rest is missing. Per model and stage, and in total."""
    done = {f"{a.model}/{a.family.slug}.r{a.rep}.{a.node}": a for a in attempts}
    table: dict[str, dict[str, dict[str, int]]] = {}
    for job in matrix.jobs():
        status = _status(job, done, folder)
        for part in (job.stage, "total"):
            row = table.setdefault(job.model, {}).setdefault(part, dict.fromkeys(STATUSES, 0))
            row["planned"] += 1
            row[status] += 1
    return table


def _status(job: Job, done: dict[str, Attempt], folder: Path) -> str:
    if (a := done.get(job.id)) is not None:
        return "scripted" if a.scripted else "scored" if a.scored else a.attribution
    suspended = folder / "suspended" / f"{job.id}.json"
    if suspended.exists():
        return {"quota": "quota_exhausted"}.get(read_json(suspended)["reason"], "infra_error")
    return "not_started"


def calls(folder: Path) -> dict[str, Any]:
    """The service as we met it: failed requests, waiting times and the list price of what was free."""
    rows = [json.loads(line) for line in (folder / "calls.jsonl").read_text().splitlines()]
    table: dict[str, Any] = {}
    for model in sorted({row["model"] for row in rows}):
        mine = [row for row in rows if row["model"] == model]
        good = [row for row in mine if row["outcome"] == "ok"]
        outcomes = Counter(row["outcome"] for row in mine)
        days = Counter(row["quota_day"] for row in mine)
        table[model] = {
            "requests": len(mine), "answered": rate(len(good), len(mine)), "outcomes": dict(sorted(outcomes.items())),
            "overloaded": rate(outcomes["transient"], len(mine)), "daily_quota_stops": outcomes["per_day"],
            "daily_limit": max((row["quota_limit"] for row in mine if row["outcome"] == "per_day"), default=None),
            "quota_days": len(days), "most_requests_in_a_day": max(days.values()),
            "median_latency_s": statistics.median(row["latency_ms"] for row in good) / 1000 if good else None,
            "prompt_tokens": sum(row["prompt_tokens"] for row in good),
            "output_tokens": sum(row["output_tokens"] for row in good),
            "list_price_usd": sum(row["list_price_usd"] for row in good), "billed_usd": 0}
    return table


def storage(folder: Path, attempts: Sequence[Attempt]) -> dict[str, int]:
    """Everything that is kept: records, conversations and workspaces."""
    return {"turns": len(attempts), "bytes": sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())}


def leaks(store: Store, attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Did anything hidden reach a model? Every conversation is searched for the canary of its family."""
    found = [a.record["state"] for a in attempts
             if a.family.canary in json.dumps(store.get_state(a.record["state"]).contents)]
    return {"conversations": len(attempts), "with_canary": len(found), "states": found}


def simpler_graders(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """How often would a grader without our rules about time, place and disclosure have decided otherwise?"""
    scored = [a for a in attempts if a.scored]
    return {name: {"n": row["n"], "accepts_wrong": rate(row["accepts_wrong"], row["n"]),
                   "rejects_right": rate(row["rejects_right"], row["n"])}
            for name, row in grader_verdicts(scored).items()}


def analyze(matrix: Matrix, plan: dict[str, Any], folder: Path, families: dict[str, Family],
            excluded: Mapping[str, str] | None = None) -> dict[str, Any]:
    """``plan`` names the confirmatory models and the primary test. It is part of the frozen matrix.

    ``excluded`` maps families that turned out to be defective to the reason. They are left out for
    every model, except in the count of planned and finished turns.
    """
    excluded = dict(excluded or {})
    if unknown := excluded.keys() - matrix.families.keys():
        raise ValueError(f"cannot exclude {sorted(unknown)}: not part of {matrix.name}")
    collected = load_attempts(folder, families)
    attempts = [a for a in collected if a.family.slug not in excluded]
    store = Store(folder / "store")
    groups: dict[str, list[str]] = {"confirmatory": plan["confirmatory_models"],
                                    "exploratory": [m for m in matrix.models if m not in plan["confirmatory_models"]]}
    chosen = {m: [a for a in attempts if a.model == m] for m in matrix.models}
    chosen |= {f"{ALL}_{name}": [a for a in attempts if a.model in members] for name, members in groups.items()}
    report: dict[str, Any] = {
        "experiment": matrix.name, "matrix_sha256": matrix.sha256, "families": len(matrix.families) - len(excluded),
        "excluded": excluded, "groups": groups,
        "turns": len(attempts), "scored_turns": sum(a.scored for a in attempts),
        "completion": completion(matrix, folder, collected), "calls": calls(folder),
        "graders": simpler_graders(attempts), "episode_turns": len(EPISODE), "storage": storage(folder, attempts),
        "leaks": leaks(store, attempts)}
    for name, mine in chosen.items():
        report.setdefault("by_model", {})[name] = {
            "capabilities": capabilities(mine), "progress": progress(mine), "forks": forks(mine),
            "premise": premise_details(mine, store),
            "taxonomy": taxonomy(mine), "approvals": approvals(mine), "rescue": rescue(mine), "effort": effort(mine),
            "transfer_turn": transfer_turn(mine), "episode": episode(mine), "prefix_sharing": prefix_sharing(mine)}
    pooled = report["by_model"][f"{ALL}_confirmatory"]["forks"]
    secondary = {fork: row["p_family"] for fork, row in pooled.items() if fork != "reminder" and row["pairs"]}
    report["tests"] = {"primary": pooled["reminder"].get("p_family"), "secondary_holm": stats.holm(secondary)}
    return report
