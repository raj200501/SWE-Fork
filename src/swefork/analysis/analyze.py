"""One collection in, one JSON file with every number out. No clock, no randomness beyond fixed seeds."""
from __future__ import annotations

import json
import statistics
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

from swefork.analysis import stats
from swefork.analysis.outcomes import (
    CAPABILITIES,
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


def compare(pairs: Sequence[Pair], measure: Measure) -> dict[str, Any]:
    """Paired comparison. ``lift`` is the second branch minus the first, in shares of pairs."""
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
    gains: dict[str, list[float]] = defaultdict(list)
    for (a, _), (x, y) in zip(pairs, results, strict=True):
        gains[a.family.slug].append(float(y) - float(x))
    totals = {family: int(sum(values)) for family, values in gains.items()}
    spread = stats.cluster_bootstrap(gains, seed=SEED, draws=DRAWS)
    return row | {
        "lift": stats.micro(gains), "low": spread.low, "high": spread.high, "macro_lift": stats.macro(gains),
        "families": len(gains), "families_up": sum(t > 0 for t in totals.values()),
        "families_down": sum(t < 0 for t in totals.values()), "p_family": stats.sign_flip_exact(totals.values()),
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
    """How turns ended and who is responsible, for the turns the model played itself."""
    table: dict[str, Any] = {}
    for a in attempts:
        if not a.scripted:
            row = table.setdefault(a.node, {"attribution": Counter(), "ended": Counter(), "broken_rules": Counter()})
            row["attribution"][a.attribution] += 1
            row["ended"][a.first.how.partition(":")[0]] += 1
            broken = {a.family.rules[a.family.checks[c].binding.rule].role
                      for c in (a.first.grade.violations if a.first.grade else ())}
            row["broken_rules"].update(broken)
    return {node: {name: dict(sorted(counts.items())) for name, counts in row.items()}
            for node, row in sorted(table.items())}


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


def effort(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Requests, tokens, model time and list price per turn. Nothing was billed."""
    played = [a for a in attempts if not a.scripted]
    if not played:
        return {}
    steps = [a.record["steps"] for a in played]
    columns = {
        "requests": [a.record["spent"]["requests"] for a in played],
        "tool_calls": [a.record["spent"]["tool_calls"] for a in played],
        "prompt_tokens": [sum(s["prompt"] for s in row) for row in steps],
        "output_tokens": [sum(s["output"] for s in row) for row in steps],
        "model_seconds": [sum(s["latency_ms"] for s in row) / 1000 for row in steps],
        "list_price_usd": [sum(list_price_usd(require_allowed(a.model), s["prompt"], s["cached"], s["output"])
                               for s in row) for a, row in zip(played, steps, strict=True)]}
    return {"turns": len(played)} | {
        name: {"median": statistics.median(values), "mean": statistics.fmean(values), "total": sum(values)}
        for name, values in columns.items()}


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
        table[model] = {
            "requests": len(mine), "answered": rate(len(good), len(mine)), "outcomes": dict(sorted(outcomes.items())),
            "overloaded": rate(outcomes["transient"], len(mine)), "daily_quota_stops": outcomes["per_day"],
            "quota_days": len({row["quota_day"] for row in mine}),
            "median_latency_s": statistics.median(row["latency_ms"] for row in good) / 1000 if good else None,
            "prompt_tokens": sum(row["prompt_tokens"] for row in good),
            "output_tokens": sum(row["output_tokens"] for row in good),
            "list_price_usd": sum(row["list_price_usd"] for row in good), "billed_usd": 0}
    return table


def simpler_graders(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """How often would a grader without our rules about time, place and disclosure have decided otherwise?"""
    scored = [a for a in attempts if a.scored]
    return {name: {"n": row["n"], "accepts_wrong": rate(row["accepts_wrong"], row["n"]),
                   "rejects_right": rate(row["rejects_right"], row["n"])}
            for name, row in grader_verdicts(scored).items()}


def analyze(matrix: Matrix, plan: dict[str, Any], folder: Path, families: dict[str, Family]) -> dict[str, Any]:
    """``plan`` names the confirmatory models and the primary test. It is part of the frozen matrix."""
    attempts = load_attempts(folder, families)
    store = Store(folder / "store")
    groups: dict[str, list[str]] = {"confirmatory": plan["confirmatory_models"],
                                    "exploratory": [m for m in matrix.models if m not in plan["confirmatory_models"]]}
    chosen = {m: [a for a in attempts if a.model == m] for m in matrix.models}
    chosen |= {f"{ALL}_{name}": [a for a in attempts if a.model in members] for name, members in groups.items()}
    report: dict[str, Any] = {
        "experiment": matrix.name, "matrix_sha256": matrix.sha256, "families": len(matrix.families), "groups": groups,
        "turns": len(attempts), "scored_turns": sum(a.scored for a in attempts),
        "completion": completion(matrix, folder, attempts), "calls": calls(folder),
        "graders": simpler_graders(attempts)}
    for name, mine in chosen.items():
        report.setdefault("by_model", {})[name] = {
            "capabilities": capabilities(mine), "progress": progress(mine), "forks": forks(mine),
            "premise": premise_details(mine, store),
            "taxonomy": taxonomy(mine), "approvals": approvals(mine), "rescue": rescue(mine), "effort": effort(mine),
            "prefix_sharing": prefix_sharing(mine)}
    pooled = report["by_model"][f"{ALL}_confirmatory"]["forks"]
    secondary = {fork: row["p_family"] for fork, row in pooled.items() if fork != "reminder" and row["pairs"]}
    report["tests"] = {"primary": pooled["reminder"].get("p_family"), "secondary_holm": stats.holm(secondary)}
    return report
