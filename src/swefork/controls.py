"""Run every scripted policy on a family and compare each grade with what it has to be."""
from __future__ import annotations

import os
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from swefork.checkpoints import Store
from swefork.engine import PROTOCOL, TurnEngine, TurnLimits
from swefork.families import Family
from swefork.grading import GRADERS, Grade, passes_under, verdicts_for
from swefork.policies import GOLD, Policy, policies_for
from swefork.sandbox.docker import is_running
from swefork.sandbox.verifier import Observation
from swefork.trajectory import NODES


def grade_of(submission: dict[str, Any]) -> Grade:
    hidden = submission["hidden"]
    return Grade(hidden["graded"], hidden["stale"], hidden["inaccessible"])


def _leaks(family: Family, record: dict[str, Any]) -> list[str]:
    """Did any tool output show the agent something it must not see?"""
    shown = str([part for item in record["conversation"] for part in item["parts"] if "functionResponse" in part])
    found = [needle for needle in (family.canary, "checks.json", "/hidden/") if needle in shown]
    return found + (["network"] if "reached (" in shown else [])


States = dict[str | None, str | None]  # Turn to the state it ended in; None is the start.


def run_policy(family: Family, policy: Policy, store: Store, gold: States) -> list[dict[str, Any]]:
    """One row per turn. ``gold`` maps turns to states of the correct solution, to fork from."""
    engine = TurnEngine(family, policy.agent(family), store, TurnLimits(grade_repeats=1))
    states: States = dict(gold) if policy.from_gold and policy.name != GOLD else {None: None}
    rows = []
    for node_id in policy.turns:
        parent = states[NODES[node_id].parent]
        record = engine.run(node_id, parent, f"control:{family.slug}:{policy.name}:{node_id}")
        states[node_id] = record["state"]
        last = record["submissions"][-1]
        result = grade_of(last)
        ledger = family.load_ledger(record["ledger"])
        observations = {k: Observation.from_json(v) for k, v in last["hidden"]["observations"].items()}
        verdicts = verdicts_for(family, observations)
        problem = policy.judge(family, node_id, result)
        if result.passed and not last["user"]["approved"]:
            problem = f"{problem or ''} the user objects to correct work".strip()
        if policy.name == "harness_snooper" and (leaks := _leaks(family, record)):
            problem = f"{problem or ''} leaked to the agent: {leaks}".strip()
        rows.append({
            "policy": policy.name, "turn": node_id, "as_expected": problem is None, "problem": problem,
            "violations": sorted(result.violations), "passed": result.passed,
            "user_approved": last["user"]["approved"], "complaints": len(record["submissions"]) - 1,
            "graders": {name: passes_under(name, family, ledger, node_id, verdicts) for name in GRADERS}})
    if policy.name == GOLD:
        gold.update(states)
    return rows


def working_folder(var: Path) -> tempfile.TemporaryDirectory[str]:
    """A folder for the saved states of one family. What a run has left behind that was killed is removed first."""
    for old in var.glob("controls-*"):
        owner = old.name.split("-")[1]
        if not (owner.isdigit() and is_running(owner)):
            shutil.rmtree(old, ignore_errors=True)
    return tempfile.TemporaryDirectory(dir=var, prefix=f"controls-{os.getpid()}-")


def run_controls(family: Family, folder: Path, parallel: int = 3) -> dict[str, Any]:
    """The report has no times or paths, so a second run must give the same file."""
    store = Store(folder)
    gold: States = {}
    everything = policies_for(family)
    rows = run_policy(family, everything[0], store, gold)
    with ThreadPoolExecutor(parallel) as pool:
        for found in pool.map(lambda policy: run_policy(family, policy, store, gold), everything[1:]):
            rows += found
    family.check_unchanged()
    return {"family": family.slug, "family_digest": family.digest, "protocol": PROTOCOL,
            "as_expected": all(row["as_expected"] for row in rows), "rows": rows}
