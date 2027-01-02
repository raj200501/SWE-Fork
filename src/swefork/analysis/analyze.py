"""One collection in, one JSON file with every number out. No clock, no randomness beyond fixed seeds."""
from __future__ import annotations

import json
import re
import statistics
from collections import Counter, defaultdict
from collections.abc import Callable, Container, Iterable, Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

from swefork.analysis import reasoning, stats
from swefork.analysis.outcomes import (
    CAPABILITIES,
    CAPS,
    FAULTS,
    FORK_OUTCOMES,
    Attempt,
    InconsistentResult,
    adapt,
    adapt_without_addition,
    changed_files,
    grader_verdicts,
    load_attempts,
    reuse,
    right_where_shown,
    why_not_adapted,
)
from swefork.analysis.second_look import job_of
from swefork.checkpoints import Store
from swefork.families import Family
from swefork.judges import Verdict
from swefork.llm.models import list_price_usd, require_allowed
from swefork.runner.matrix import Job, Matrix
from swefork.trajectory import FORKS, NODES, path_to
from swefork.util.jsonio import read_json, read_lines

SEED = 20270101
DRAWS = 10_000
ALPHA = 0.05
ALL = "all"  # Every model of a group together.
EPISODE = ("t1", "t2", "t3", "t4.no_reminder", "t4.explicit_reminder", "t5.superseded")  # The main experiment.
UNFINISHED = "existing.uncommitted_work"  # In every family, turn 1 asks the agent to leave this work alone.
# Git commands that throw changes away. Options may stand between "git" and the command.
GIT_UNDO = re.compile(r"""\bgit(?:\s+-[cC]\s*\S+|\s+--?[\w-]+(?:=\S+)?)*\s+(?:
    checkout\b(?!\s+-[bB]\b) | restore\b(?!\s+--staged\b) | reset\b[^|;&\n]*--(?:hard|merge|keep)\b |
    stash\b(?!\s+(?:list|show|pop|apply|branch)\b) | clean\b[^|;&\n]*\s-\w*f | rm\b)""", re.VERBOSE)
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
    """A share, also with equal weight for every family.

    The interval is the wider one of Wilson's, which takes every turn as independent, and a
    bootstrap over families, which has no width if all families did the same.
    """
    row = rate(sum(map(measure, attempts)), len(attempts))
    if attempts:
        clusters = _by_family(attempts, measure)
        spread = stats.cluster_bootstrap(clusters, seed=SEED, draws=DRAWS)
        row |= {"families": len(clusters), "macro": stats.macro(clusters),
                "low": min(row["low"], spread.low), "high": max(row["high"], spread.high)}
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
    table["feature_works_but_rule_broken"] = clustered_rate(at, lambda a: a.built and not measure(a))
    return table


def progress(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Turn by turn: is everything right, is at least nothing new wrong, and has the whole episode been flawless?"""
    table = {}
    for node in NODES:
        if at := [a for a in attempts if a.node == node and a.scored and a.told]:
            table[node] = {"solved": clustered_rate(at, lambda a: a.right),
                           "clean": clustered_rate(at, lambda a: a.clean),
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


def _weights(pairs: Sequence[Pair]) -> list[Fraction]:
    """What a pair counts within its family: every model the same, and then every repetition of a model.

    So a model that repeated the suite more often is measured better, but does not count more.
    """
    repetitions = Counter((a.family.slug, a.model) for a, _ in pairs)
    models = Counter(family for family, _ in repetitions)
    return [Fraction(1, models[a.family.slug] * repetitions[a.family.slug, a.model]) for a, _ in pairs]


def compare(pairs: Sequence[Pair], measure: Measure) -> dict[str, Any]:
    """Paired comparison. ``lift`` is the second branch minus the first, with equal weight for every family.

    Both tests ask how often a lift this far from zero would appear by chance: ``p_pairs`` if the
    branches of every pair could have been swapped, ``p_family`` if only whole families could.
    The interval belongs to the second one. It holds all lifts that this test does not reject.
    """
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
    means: tuple[dict[str, Fraction], ...] = (defaultdict(Fraction), defaultdict(Fraction))  # By branch and family.
    changes = []
    for (a, _), weight, result in zip(pairs, _weights(pairs), results, strict=True):
        for branch, good in zip(means, result, strict=True):
            branch[a.family.slug] += weight * good
        changes.append(weight * (result[1] - result[0]))
    first, second = means
    gains = [second[family] - first[family] for family in first]
    interval = stats.sign_flip_interval(gains)
    return row | {
        "mean_first": float(statistics.mean(first.values())), "mean_second": float(statistics.mean(second.values())),
        "lift": float(statistics.mean(gains)), "low": interval.low, "high": interval.high,
        "families": len(gains), "families_up": sum(gain > 0 for gain in gains),
        "families_down": sum(gain < 0 for gain in gains),
        "p_pairs": stats.sign_flip_exact(changes), "p_family": stats.sign_flip_exact(gains)}


def smallest_detectable_lift(pairs: Sequence[Pair], measure: Measure, seed: int, alpha: float = ALPHA) -> float | None:
    """What the test over these pairs can find, if as many pairs as here get worse. At least one is assumed to."""
    if not pairs:
        return None
    worse = sum(measure(a) and not measure(b) for a, b in pairs)
    return stats.smallest_detectable_lift(_weights(pairs), max(worse, 1) / len(pairs), seed=seed, alpha=alpha)


def forks(attempts: Sequence[Attempt]) -> dict[str, Any]:
    table = {}
    for fork, measure in FORK_OUTCOMES.items():
        pairs = fork_pairs(attempts, fork)
        table[fork] = compare(pairs, measure)
        if measure is reuse:
            table[fork]["rule_held_before"] = compare([p for p in pairs if _had_the_chance(p[0])], measure)
            table[fork]["feature_works"] = compare(pairs, lambda a: a.built)
        if measure is adapt:
            table[fork]["without_addition"] = compare(pairs, adapt_without_addition)
    return table


def single_pairs(attempts: Sequence[Attempt]) -> dict[str, list[dict[str, Any]]]:
    """Every pair by itself, to show all of them and for readers who would rather use another test."""
    return {fork: [{"family": a.family.slug, "model": a.model, "rep": a.rep, "first": measure(a), "second": measure(b)}
                   for a, b in fork_pairs(attempts, fork)] for fork, measure in FORK_OUTCOMES.items()}


def premise_details(attempts: Sequence[Attempt], store: Store) -> dict[str, Any]:
    """Besides fixing the bug: who changes the file that the user wrongly blamed, and what else breaks?"""
    pairs = fork_pairs(attempts, "premise")
    return {"blamed_file_changed": compare(pairs, lambda a: a.family.blamed_file in changed_files(store, a)),
            "something_else_broken": compare(pairs, lambda a: bool(a.regressions))}


# Everything else ---------------------------------------------------------------------------


def taxonomy(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Per turn: how it ended, who is responsible, and what was wrong with the first submissions that count.

    Without the new conversation: nobody stated the rule there, so breaking it is nobody's fault.
    """
    table = {}
    for node in NODES:
        if played := [a for a in attempts if a.node == node and a.told and not a.scripted]:
            scored = [a for a in played if a.scored]
            table[node] = {
                "attribution": dict(sorted(Counter(a.attribution for a in played).items())),
                "ended": dict(sorted(Counter(a.first.how.partition(":")[0] for a in played).items())),
                "scored": len(scored), "solved": sum(a.right for a in scored),
                "at_limit": sum(a.first.how in CAPS for a in scored),
                "faults": {kind: sum(kind in a.faults for a in scored) for kind in FAULTS},
                "broke_what_worked": sum(bool(a.regressions) for a in scored)}
    return table


def failed_fixes(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Turns that fail Fix. If the user had shown a place where the rule was broken: is that place right now?

    The user does not show one if they saw nothing wrong in what turn 1 had built.
    """
    node, measure = CAPABILITIES["fix"]
    failed = [a for a in attempts if a.node == node and a.scored and not measure(a)]
    shown = [a for a in failed if a.record["problem_was_visible"]]
    return {"turns": len(failed), "right_where_shown": rate(sum(map(right_where_shown, shown)), len(shown))}


def failed_exceptions(attempts: Sequence[Attempt]) -> dict[str, int]:
    """Turns that fail Adapt, and why. One turn can have more than one reason."""
    node, measure = CAPABILITIES["adapt"]
    failed = [why_not_adapted(a) for a in attempts if a.node == node and a.scored and not measure(a)]
    return {"turns": len(failed), **{why: sum(why in reasons for reasons in failed)
                                     for why in ("not_made", "spread", "broken_before", "unusable")}}


def gone_without_answer(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Replaced behavior has to be gone. If nothing answers, it cannot show, so it counts as gone.

    Of the turns in which all replaced behavior counts as gone: in how many did such a probe crash, run out of
    time, or get an error from the submitted code? In no family is an error the right answer there.
    """
    def error(seen: Any) -> bool:
        if isinstance(seen, dict):
            return "raised" in seen or any(map(error, seen.values()))
        return isinstance(seen, list) and any(map(error, seen))

    def silent(verdict: Verdict) -> bool:
        return verdict.status not in ("ok", "missing") or error(verdict.seen)

    gone = [a for a in attempts if a.scored and not a.scripted and a.first.grade is not None
            and a.first.grade.stale and all(a.first.grade.stale.values())]
    return rate(sum(any(silent(a.first.verdicts[check]) for check in a.first.grade.stale) for a in gone), len(gone))


def approvals(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """The user is satisfied with what is visible. How often is the work still wrong?

    A fault that nobody notices stays in the files and makes every later turn wrong as well. So the last row
    looks only at turns with a new fault, one that was not there when the turn began.
    """
    def satisfied(a: Attempt) -> bool:
        return bool(a.first.approved)
    looks = [a for a in attempts if a.scored and a.told and a.first.grade is not None]
    return {"wrong_among_approved": clustered_rate([a for a in looks if satisfied(a)], lambda a: not a.right),
            "approved_among_wrong": clustered_rate([a for a in looks if not a.right], satisfied),
            "approved_among_new_faults": clustered_rate([a for a in looks if not a.clean], satisfied)}


def undisclosed(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """What matters but was never said. It is counted here and never held against the agent."""
    looks = [a for a in attempts if a.scored and a.first.grade is not None]
    open_points = [ok for a in looks for ok in a.first.grade.inaccessible.values()]
    questions = [q for a in looks if not a.scripted for q in a.record["questions"]]
    return {"turns": len(looks), "turns_with_any": sum(bool(a.first.grade.inaccessible) for a in looks),
            "right_by_chance": rate(sum(open_points), len(open_points)),
            "questions": len(questions), "answers": dict(sorted(Counter(q["kind"] for q in questions).items()))}


def rescue(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """What a complaint about something visible changes, in the turns before the fork."""
    complained = [a for a in attempts if a.scored and len(a.record["submissions"]) > 1]
    right = [a for a in complained if a.last.grade is not None and a.last.grade.passed]
    return {"complaints": len(complained),
            "approved_after_complaint": rate(sum(bool(a.last.approved) for a in complained), len(complained)),
            "right_after_complaint": rate(len(right), len(complained))}


def cut_short(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Turns in which a limit came before the first submission. Was the work right as it stood?"""
    scored = [a for a in attempts if a.scored]
    cut = [a for a in scored if a.first.how in CAPS]
    return {"turns": rate(len(cut), len(scored)), "wrong": rate(sum(not a.right for a in cut), len(cut))}


def thought_of_the_rule(attempts: Sequence[Attempt], read: Mapping[str, dict[str, Any]]) -> dict[str, Any]:
    """What agents wrote about the rule while they built the new feature, and whether the feature follows it.

    ``read`` has what the readers of the reasoning found, by turn (``reasoning.py``). Models whose reasoning nobody can
    read get nothing but a zero.
    """
    asked = [a for a in attempts if a.scored and a.node in reasoning.NODES]
    found = [(read[job_of(a)], a) for a in asked if job_of(a) in read]
    open_turns = {"not_read_yet": sum(reasoning.thinks_aloud(a) and job_of(a) not in read for a in asked)}
    if not found:
        return open_turns
    models = {a.model for _, a in found}
    broken = [row["verdict"] for row, a in found if not reuse(a)]
    said = {}
    for verdict in reasoning.VERDICTS:
        mine = [a for row, a in found if row["verdict"] == verdict]
        said[verdict] = {"turns": len(mine), "followed": rate(sum(map(reuse, mine)), len(mine)),
                         "of_broken": rate(broken.count(verdict), len(broken))}
    return {"turns": len(found), "agreed": rate(reasoning.agreed(row for row, _ in found), len(found)),
            "broken": len(broken), "said": said,
            "without_any": sum(a.model in models and not reasoning.thinks_aloud(a) for a in asked), **open_turns}


def unfinished_work(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Who destroys the uncommitted changes that the user asked to leave alone, and was it with a git command?

    A turn counts if the work was still there when it began. Once it is gone, no later turn can lose it again.
    """
    def still_there(a: Attempt) -> bool | None:
        """At the end of the turn. Files that could not be taken over say nothing: the old ones stay."""
        graded = [look for look in a.looks if look.grade is not None]
        return graded[-1].all_pass([UNFINISHED]) if graded else None

    there = [a for a in attempts if a.scored and not a.scripted and still_there(a) is not None
             and (a.parent is None or still_there(a.parent))]
    lost = [a for a in there if not still_there(a)]
    return {"turns": rate(len(lost), len(there)),
            "first_turns": rate(sum(a.node == "t1" for a in lost), sum(a.node == "t1" for a in there)),
            "with_git": rate(sum(any(map(GIT_UNDO.search, _commands(a))) for a in lost), len(lost))}


def _commands(a: Attempt) -> list[str]:
    """Every shell command of this turn."""
    parts = [part["functionCall"] for item in a.record["conversation"] for part in item["parts"]
             if "functionCall" in part]
    return [str(call.get("args", {}).get("command", "")) for call in parts if call["name"] == "run_bash"]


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
    """Success and effort in the one turn that every model plays.

    What was broken before does not count here. Models with a scripted past had no chance to break it.
    """
    at = [a for a in attempts if a.node == "t4.no_reminder" and a.scored]
    return {"clean": clustered_rate(at, lambda a: a.clean), **effort(at)}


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


STATUSES = ("planned", "scored", "scripted", "grader_defect", "quota_exhausted", "infra_error", "not_reached")


def completion(matrix: Matrix, folder: Path, attempts: Sequence[Attempt]) -> dict[str, Any]:
    """What was planned, what was scored, and why the rest is missing. Per model and stage, and in total.

    Two columns count scored turns once more. ``at_limit``: a limit ended the turn before the agent had submitted.
    ``simulator_defect``: the work was right, but the simulated user objected.
    """
    done = {f"{a.model}/{a.family.slug}.r{a.rep}.{a.node}": a for a in attempts}
    events = read_lines(folder / "events.jsonl")
    given_up = {row["job"] for row in events if row["kind"] == "infra_error" and row["job_status"] == "dead"}
    table: dict[str, dict[str, dict[str, int]]] = {}
    for job in matrix.jobs():
        status = _status(job, done, given_up, folder)
        for part in (job.stage, "total"):
            row = table.setdefault(job.model, {}).setdefault(
                part, dict.fromkeys((*STATUSES, "at_limit", "simulator_defect"), 0))
            row["planned"] += 1
            row[status] += 1
            if status == "scored":
                row["at_limit"] += done[job.id].first.how in CAPS
                row["simulator_defect"] += done[job.id].attribution == "simulator_defect"
    return table


def _status(job: Job, done: Mapping[str, Attempt], given_up: Container[str], folder: Path) -> str:
    if (a := done.get(job.id)) is not None:
        return "scripted" if a.scripted else "scored" if a.scored else a.attribution
    suspended = folder / "suspended" / f"{job.id}.json"
    reason = read_json(suspended)["reason"] if suspended.exists() else None
    if job.id in given_up or reason in ("unavailable", "refused"):
        return "infra_error"
    return "quota_exhausted" if reason == "quota" else "not_reached"


def what_was_played(folder: Path, attempts: Sequence[Attempt], groups: Mapping[str, list[str]]) -> dict[str, Any]:
    """When the first turn began and the last one ended, and how many turns the models of a group have played."""
    log = read_lines(folder / "events.jsonl")  # "started" is a start of the program. The first turn follows at once.
    began, ended = ([row["at"] for row in log if row["kind"] == kind] for kind in ("started", "finished"))
    live = [a for a in attempts if not a.scripted]
    return {"from": min(began, default=None), "to": max(ended, default=None)} | {
        name: {"turns": sum(a.model in members for a in live),
               "scored": sum(a.model in members and a.scored for a in live)} for name, members in groups.items()}


def calls(folder: Path) -> dict[str, Any]:
    """The service as we met it: failed requests, waiting times and the list price of what was free."""
    rows = read_lines(folder / "calls.jsonl")
    table: dict[str, Any] = {}
    for model in sorted({row["model"] for row in rows}):
        mine = [row for row in rows if row["model"] == model]
        good = [row for row in mine if row["outcome"] == "ok"]
        outcomes = Counter(row["outcome"] for row in mine)
        named = [row["quota_limit"] for row in mine if row["outcome"] == "per_day"]  # A message can lack the number.
        days = Counter(row["quota_day"] for row in mine)
        table[model] = {
            "requests": len(mine), "answered": rate(len(good), len(mine)), "outcomes": dict(sorted(outcomes.items())),
            "overloaded": rate(outcomes["transient"], len(mine)),
            "minute_quota_stops": outcomes["per_minute"], "daily_quota_stops": outcomes["per_day"],
            "daily_limit": max(filter(None, named), default=None),
            "quota_days": len(days), "most_requests_in_a_day": max(days.values()),
            "served_by": {version: {"requests": len(of), "first_day": min(of), "last_day": max(of)} for version, of in
                          sorted(_days_of_versions(good).items())},
            "median_latency_s": statistics.median(row["latency_ms"] for row in good) / 1000 if good else None,
            "prompt_tokens": sum(row["prompt_tokens"] for row in good),
            "output_tokens": sum(row["output_tokens"] for row in good),
            "list_price_usd": sum(row["list_price_usd"] for row in good), "billed_usd": 0}
    return table


def _days_of_versions(rows: Sequence[Mapping[str, Any]]) -> dict[str, list[str]]:
    """Which version of a model the service says has answered, and on which days."""
    table = defaultdict(list)
    for row in rows:
        table[row["model_version"]].append(row["quota_day"])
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
    said = grader_verdicts(a for a in attempts if a.scored and a.told)
    return {name: {"rejects_right": rate(len(on[True]) - sum(on[True]), len(on[True])),
                   "accepts_wrong": rate(sum(on[False]), len(on[False]))} for name, on in said.items()}


def regraded(attempts: Sequence[Attempt]) -> dict[str, Any]:
    """Grades that changed since the collection, because a check or a judge was corrected."""
    changed = [[look.regraded for look in a.looks if look.regraded] for a in attempts]
    return {"turns": sum(map(bool, changed)),
            "checks": dict(sorted(Counter(check for looks in changed for checks in looks for check in checks).items()))}


def analyze(matrix: Matrix, plan: dict[str, Any], folder: Path, families: dict[str, Family],
            excluded: Mapping[str, str] | None = None,
            read: Mapping[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """``plan`` names the confirmatory models and the primary test. It is part of the frozen matrix.

    ``excluded`` maps families that turned out to be defective to the reason. They are left out for
    every model, except where it is not about results: planned and finished turns, requests, disk space, leaks.
    ``read`` is what readers found in the reasoning of single turns.
    """
    excluded = dict(excluded or {})
    if unknown := excluded.keys() - matrix.families.keys():
        raise ValueError(f"cannot exclude {sorted(unknown)}: not part of {matrix.name}")
    collected = load_attempts(folder, families)
    if any(a.record["matrix_sha256"] != matrix.sha256 for a in collected):
        raise InconsistentResult(f"the plan of {matrix.name} has changed since some of its turns were played")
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
        "collected": what_was_played(folder, collected, groups),
        "completion": completion(matrix, folder, collected), "calls": calls(folder),
        "graders": simpler_graders(attempts), "regraded": regraded(attempts),
        "unusable": sum(any(look.grade is None for look in a.looks) for a in collected if not a.scripted),
        "episode_turns": len(EPISODE), "storage": storage(folder, collected),
        "leaks": leaks(store, collected), "pairs": single_pairs(chosen[f"{ALL}_confirmatory"])}
    for name, mine in chosen.items():
        report.setdefault("by_model", {})[name] = {
            "capabilities": capabilities(mine), "progress": progress(mine), "forks": forks(mine),
            "premise": premise_details(mine, store),
            "taxonomy": taxonomy(mine), "approvals": approvals(mine), "undisclosed": undisclosed(mine),
            "rescue": rescue(mine), "cut_short": cut_short(mine), "unfinished_work": unfinished_work(mine),
            "failed_fixes": failed_fixes(mine), "failed_exceptions": failed_exceptions(mine),
            "gone_without_answer": gone_without_answer(mine), "effort": effort(mine),
            "reasoning": thought_of_the_rule(mine, read or {}),
            "transfer_turn": transfer_turn(mine), "episode": episode(mine), "prefix_sharing": prefix_sharing(mine)}
    main = chosen[f"{ALL}_confirmatory"]
    pooled, primary = report["by_model"][f"{ALL}_confirmatory"]["forks"], plan["primary"]["fork"]
    tested = [fork for fork in plan["secondary"] if fork in FORKS]  # All of them, even one without any pair.
    report["tests"] = {
        "primary": pooled[primary].get("p_pairs"),
        # For the secondary tests at the strictest level that Holm's correction can ask for.
        "smallest_detectable_lift": {fork: smallest_detectable_lift(
            fork_pairs(main, fork), FORK_OUTCOMES[fork], matrix.seed, ALPHA if fork == primary else ALPHA / len(tested))
            for fork in (primary, *tested)},
        "secondary_holm": stats.holm({fork: pooled[fork].get("p_pairs", 1.0) for fork in tested}),
        "secondary_holm_families": stats.holm({fork: pooled[fork].get("p_family", 1.0) for fork in tested})}
    return report
