"""Grade one step of an exported task, inside Harbor's verifier container.

Runs as root. Submitted code runs as UID 1000, one probe after another, and cannot read the
folder with the expected values. That is weaker than our own harness, where they never enter
a container at all.
"""
from __future__ import annotations

import io
import json
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from swefork.judges import Check, judge_all
from swefork.sandbox.tree import AGENT_UID, Tree, WorkspaceRejected
from swefork.sandbox.verifier import (
    OBSERVER,
    Observation,
    ProbeLimits,
    observer_input,
    probe_archive,
    read_reports,
    to_observation,
)

LOGS = Path("/logs/verifier")


def _empty(folder: str) -> None:
    """A fresh folder for the next probe, so that nothing of the last one is left."""
    for entry in os.scandir(folder) if os.path.isdir(folder) else ():
        shutil.rmtree(entry.path) if entry.is_dir(follow_symlinks=False) else os.unlink(entry.path)
    os.makedirs(folder, exist_ok=True)
    os.chown(folder, AGENT_UID, AGENT_UID)


def observe(probe: str, source: str, archive: bytes, limits: ProbeLimits) -> Observation:
    for folder in ("/work", "/tmp"):
        _empty(folder)
    nonce = f"obs-{secrets.token_hex(16)}:"
    try:
        done = subprocess.run([sys.executable, "-I", "-c", OBSERVER], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              input=observer_input(nonce, [probe], source, archive, limits), cwd="/work",
                              user=AGENT_UID, group=AGENT_UID, extra_groups=[], timeout=limits.seconds + 45,
                              env={"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8"})
    except subprocess.TimeoutExpired:
        return Observation(probe, "timeout")
    report = read_reports(done.stdout, nonce, [probe]).get(probe)
    return to_observation(probe, report, 1) if report else Observation(probe, "observer_killed")


def results(step: dict[str, Any], source: str, workspace: Tree) -> dict[str, bool]:
    """For every check that counts at this step: did the agent do the right thing?"""
    checks = [Check.from_json(row) for row in step["checks"]]
    archive, limits = probe_archive(workspace), ProbeLimits()
    seen = {probe: observe(probe, source, archive, limits) for probe in sorted({check.probe for check in checks})}
    verdicts = judge_all(checks, seen)
    return {check.id: verdicts[check.id].passed == (check.id not in step["must_fail"]) for check in checks}


def main() -> None:
    tests = Path(sys.argv[1])
    step = json.loads((tests / "step.json").read_text(encoding="utf-8"))
    archive = subprocess.run(["tar", "-cf", "-", "-C", "/", "workspace"], stdout=subprocess.PIPE, check=True).stdout
    try:
        tree = Tree.from_tar(io.BytesIO(archive), roots={"/workspace": "workspace"}).under("workspace")
        right = results(step, (tests / "probes.py").read_text(encoding="utf-8"), tree)
    except WorkspaceRejected as problem:
        print(f"the workspace cannot be graded: {problem}")
        right = {row["id"]: False for row in step["checks"]}
    reward = {"reward": float(all(right.values()))}
    reward |= {name: float(all(right[check] for check in members)) for name, members in step["measures"].items()}
    LOGS.mkdir(parents=True, exist_ok=True)
    (LOGS / "checks.json").write_text(json.dumps(right, indent=1, sort_keys=True))
    (LOGS / "reward.json").write_text(json.dumps(reward))
    print(f"{sum(right.values())} of {len(right)} checks are right; {json.dumps(reward)}")
