"""Write families as multi-step tasks in Harbor's format.

Every path through the tree of turns becomes one task. What is lost on the way is listed in
docs/HARBOR.md: above all, Harbor does not fork a running episode, so exported branches do
not share their past, and nobody answers questions or complains.
"""
from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from swefork.families import Family
from swefork.sandbox.docker import BASE_IMAGES
from swefork.sandbox.tree import File, Tree
from swefork.trajectory import NODES, path_to
from swefork.util.jsonio import read_json

# The ends of the tree. The placebo branch would be a copy of the first one.
ENDS = ("t4.no_reminder", "t5.superseded", "t5.monotonic", "t4.neutral_bug", "t4.wrong_premise")
# The part of this package that the grader needs. It only uses the standard library.
_GRADER = ("__init__.py", "judges.py", "ledger.py", "harbor/__init__.py", "harbor/grade.py", "sandbox/__init__.py",
           "sandbox/docker.py", "sandbox/observer.py", "sandbox/slots.py", "sandbox/tree.py", "sandbox/verifier.py",
           "util/__init__.py", "util/jsonio.py")

_AGENT_IMAGE = f"""FROM {BASE_IMAGES["agent"]}
RUN useradd --create-home --uid 1000 agent
COPY workspace.tar /tmp/
RUN mkdir /workspace && tar -xf /tmp/workspace.tar -C /workspace && chown -R agent:agent /workspace \\
    && rm /tmp/workspace.tar
WORKDIR /workspace
USER agent
"""
_VERIFIER_IMAGE = f"""FROM {BASE_IMAGES["verifier"]}
COPY . /tests/
RUN chmod -R go= /tests
"""
_TEST = """#!/bin/sh
exec python -I /tests/grader.zip /tests
"""
_TASK = """\
schema_version = "1.4"
artifacts = [{{ source = "/workspace", exclude = ["__pycache__"] }}]
multi_step_reward_strategy = "final"

[task]
name = {name}
description = {description}
keywords = ["multi-turn", "python", "ai-written"]

[metadata]
origin = "Written by AI agents for SWE-Fork. Not taken from a real conversation."
family = {family}
path = {path}
canary = {canary}

[environment]
workdir = "/workspace"
cpus = 2
memory_mb = 1024

# No network but the model's API: add its host with --allow-agent-host.
[agent]
user = "agent"
timeout_sec = 1800.0
network_mode = "allowlist"
allowed_hosts = []

[verifier]
environment_mode = "separate"
timeout_sec = 900.0

[verifier.environment]
network_mode = "no-network"
cpus = 2
memory_mb = 1024
"""


def _slug(text: str) -> str:
    return text.replace("_", "-").replace(".", "-")


def grader_archive() -> bytes:
    """The grader as one file that Python can import from. Equal source gives equal bytes."""
    source, buffer = Path(__file__).parents[1], io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in _GRADER:
            archive.writestr(zipfile.ZipInfo(f"swefork/{name}"), (source / name).read_bytes())
        archive.writestr(zipfile.ZipInfo("__main__.py"), "from swefork.harbor.grade import main\n\nmain()\n")
    return buffer.getvalue()


def step_spec(family: Family, node_id: str) -> dict[str, Any]:
    """The checks that count after this turn, for an agent that was told exactly what the messages say."""
    groups = family.partition(family.ledger_at(node_id))
    counting = [*groups.graded, *groups.stale]
    roles = {check: family.rules[family.checks[check].binding.rule].role for check in counting}
    members: Mapping[str, list[str]] = {
        "fix": [c for c in counting if node_id == "t2" and roles[c] == "standing"],
        "reuse": [c for c in counting if node_id in ("t4.no_reminder", "t4.explicit_reminder")
                  and c in family.transfer_checks],
        "adapt": [c for c in counting if node_id.startswith("t5") and roles[c] in ("standing", "exception")],
        "repaired": [c for c in counting if NODES[node_id].discloses == ("bugfix",) and roles[c] == "bugfix"]}
    rows = [row for row in read_json(family.root / "hidden/checks.json") if row["id"] in counting]
    return {"checks": rows, "must_fail": sorted(groups.stale),
            "measures": {name: checks for name, checks in members.items() if checks}}


def _solution(before: Tree, after: Tree) -> dict[str, File]:
    changed = {path: node for path, node in after.items() if isinstance(node, File) and before.get(path) != node}
    gone = sorted(path for path, node in before.items() if isinstance(node, File) and path not in after)
    script = ["#!/bin/sh", "set -eu", "cp -r /solution/files/. /workspace/"]
    script += [f"rm /workspace/{path}" for path in gone]
    return {f"files/{path}": node for path, node in changed.items()} | {
        "solve.sh": File(("\n".join(script) + "\n").encode(), executable=True)}


def export(family: Family, end: str) -> tuple[str, Tree]:
    """Name and files of one task."""
    name, nodes = f"{_slug(family.slug)}--{_slug(end)}", path_to(end)
    steps = "".join(f'\n[[steps]]\nname = "{_slug(node.id)}"\n' for node in nodes)
    task = _TASK.format(name=json.dumps(f"swe-fork/{name}"), family=json.dumps(family.slug), path=json.dumps(end),
                        description=json.dumps(f"{family.title}: {' > '.join(node.id for node in nodes)}"),
                        canary=json.dumps(family.canary)) + steps
    files: dict[str, File] = {
        "task.toml": File(task.encode()), "environment/Dockerfile": File(_AGENT_IMAGE.encode()),
        "environment/workspace.tar": File(family.start_with_git.to_tar())}
    before, grader = family.start, File(grader_archive())
    for node in nodes:
        message, after = family.message(node.id, symptom_visible=False), family.reference(node.id)
        if node.parent is None:
            message = "You are working on the project in `/workspace`.\n\n" + message
        spec = json.dumps(step_spec(family, node.id), indent=1, ensure_ascii=False)
        content = {"instruction.md": File((message + "\n").encode()),
                   "tests/Dockerfile": File(_VERIFIER_IMAGE.encode()), "tests/grader.zip": grader,
                   "tests/probes.py": File(family.probes_source.encode()), "tests/step.json": File(spec.encode()),
                   "tests/test.sh": File(_TEST.encode(), executable=True)}
        content |= {f"solution/{path}": node for path, node in _solution(before, after).items()}
        files |= {f"steps/{_slug(node.id)}/{path}": file for path, file in content.items()}
        before = after
    return name, Tree(files)


def write(tree: Tree, folder: Path) -> None:
    for path, node in tree.items():
        if isinstance(node, File):
            target = folder / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(node.data)
            target.chmod(0o755 if node.executable else 0o644)
