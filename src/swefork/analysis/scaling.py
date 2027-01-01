"""What would it take to grow from this suite to 10,000 task families?

The report keeps three things apart: what was measured here, what is only assumed, and what
follows from the two. Every projection is a straight line through measured means, except for
the smallest detectable lift, so it says where the work would go, not what it would cost to
the day. One task is one family, and every model plays it once.
"""
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from swefork.analysis import stats
from swefork.util.jsonio import read_json

SIZES = (100, 300, 1_000, 3_000, 10_000)

ASSUMED: dict[str, float] = {
    "authors_side_by_side": 8,       # Coding agents that write families at the same time, as we did.
    "review_hours_per_family": 0.5,  # A person reads and tries a finished family. Nobody has done that here.
    "grading_machines": 1,           # Like the one of the benchmark.
    "power": 0.8,
    "alpha": 0.05}


def _authoring(folder: Path) -> dict[str, Any]:
    rows = [read_json(path) for path in sorted(folder.glob("*.json"))]
    author, review = ([row[part]["minutes"] for row in rows] for part in ("author", "blind_solver"))
    return {"families": len(rows), "author_minutes": sum(author) / len(rows),
            "blind_solver_minutes": sum(review) / len(rows),
            "output_tokens": sum(row[part]["output_tokens"] for row in rows for part in ("author", "blind_solver"))
            / len(rows),
            "changed_after_blind_solve": {"hits": sum(row["changed_after_blind_solve"] for row in rows), "n": len(rows),
                                          "rate": sum(row["changed_after_blind_solve"] for row in rows) / len(rows)}}


def _trace_yield(study: Mapping[str, Any]) -> dict[str, Any]:
    """Public conversations with a rule and later work to apply it to, as estimated from the sample that was read."""
    steps = study["text_sample"]["passing_up_to_gate_among_tasks_that_pass_the_metadata_gates"]
    found, total = steps["work_after_rule"]["estimated_number"], study["metadata_funnel"]["total"]
    return {"conversations": total, "candidates": found["number"], "low": found["low"], "high": found["high"],
            "rate": found["number"] / total}


def measure(results: Path, live: Mapping[str, Any]) -> dict[str, Any]:
    """Collect what the projections need. ``live`` is the analysis of the experiment."""
    bench = read_json(results / "benchmark.json")
    fastest = max(bench["grading"], key=lambda row: row["turns_per_hour"])
    models = {}
    for model, calls in live["calls"].items():
        episode = live["by_model"][model]["episode"]
        if episode["complete"]:  # Only models that played the past themselves show what an episode takes.
            models[model] = {"shared": episode["shared"], "separate": episode["separate"], "saved": episode["saved"],
                             "requests_a_day": calls["daily_limit"] or calls["most_requests_in_a_day"],
                             "daily_limit_reached": calls["daily_limit"] is not None}
    reminder = live["by_model"]["all_confirmatory"]["forks"]["reminder"]
    return {"models": models, "turns_per_episode": live["episode_turns"],
            "bytes_per_turn": live["storage"]["bytes"] / live["storage"]["turns"],
            "graded_turns_per_hour": fastest["turns_per_hour"], "grading_containers": fastest["containers"],
            "fork_seconds": bench["forking"]["save_seconds"] + bench["forking"]["start"][0]["seconds"],
            "authoring": _authoring(results / "authoring"),
            "trace_yield": _trace_yield(read_json(results / "traces" / "agentlogs.json")),
            "pairs_lost_by_reminder": {"hits": reminder["only_first"], "n": reminder["pairs"],
                                       "rate": reminder["only_first"] / reminder["pairs"]}}


def project(measured: Mapping[str, Any], assumed: Mapping[str, float], families: int) -> dict[str, Any]:
    """What ``families`` families take, if everything goes on as measured."""
    writing = measured["authoring"]["author_minutes"] + measured["authoring"]["blind_solver_minutes"]
    turns = families * measured["turns_per_episode"]
    loss = max(measured["pairs_lost_by_reminder"]["rate"], 1 / measured["pairs_lost_by_reminder"]["n"])
    return {
        "families": families,
        "writing_days": families * writing / assumed["authors_side_by_side"] / (60 * 24),
        "review_hours": families * assumed["review_hours_per_family"],
        "conversations_needed": families / rate if (rate := measured["trace_yield"]["rate"]) else None,
        "grading_hours_per_model": turns / measured["graded_turns_per_hour"] / assumed["grading_machines"],
        "gigabytes_per_model": turns * measured["bytes_per_turn"] / 1e9,
        "detectable_lift": stats.detectable_lift(families, loss, assumed["power"], assumed["alpha"]),
        "models": {model: {
            "requests": families * row["shared"]["requests"],
            "free_tier_days": families * row["shared"]["requests"] / row["requests_a_day"],
            "free_tier_days_without_sharing": families * row["separate"]["requests"] / row["requests_a_day"],
            "list_price_usd": families * row["shared"]["list_price_usd"]} for model, row in measured["models"].items()}}


def report(results: Path, live: Mapping[str, Any]) -> dict[str, Any]:
    measured = measure(results, live)
    return {"measured": measured, "assumed": ASSUMED,
            "projected": {str(size): project(measured, ASSUMED, size) for size in SIZES}}
