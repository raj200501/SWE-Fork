"""The Harbor export: the right checks at the right step, and nothing hidden where an agent can see it."""
from __future__ import annotations

import io
import tarfile
import tomllib
import zipfile
from pathlib import Path

import pytest

from swefork.families import load_families
from swefork.harbor.export import ENDS, export, grader_archive, step_spec, write
from swefork.sandbox.tree import File, Tree
from swefork.trajectory import NODES, path_to

FAMILY, = load_families(Path(__file__).parents[2] / "fixtures" / "families", ["helpdesk_portal"])


def files(end: str) -> dict[str, bytes]:
    return export(FAMILY, end)[1].files()


@pytest.mark.parametrize("end", ENDS)
def test_every_path_is_one_task_with_a_step_per_turn(end):
    task = tomllib.loads(files(end)["task.toml"].decode())
    names = [step["name"] for step in task["steps"]]
    assert len(names) == len(path_to(end)) == NODES[end].turn
    for name in names:
        for part in ("instruction.md", "tests/test.sh", "tests/Dockerfile", "solution/solve.sh"):
            assert f"steps/{name}/{part}" in files(end)
    assert task["verifier"]["environment_mode"] == "separate" and task["agent"]["allowed_hosts"] == []


def test_all_branches_but_those_that_repeat_a_message_are_covered():
    covered = {node.id for end in ENDS for node in path_to(end)}
    assert set(NODES) - covered == {"t4.placebo", "t4.new_chat"}


def test_the_agents_image_holds_only_the_starting_repository():
    content = files("t5.superseded")
    with tarfile.open(fileobj=io.BytesIO(content["environment/workspace.tar"])) as archive:
        inside = {member.name: archive.extractfile(member).read() for member in archive if member.isreg()}
    assert {path for path in inside if not path.startswith(".git/")} == set(FAMILY.start.files())
    shown = b"\n".join([*inside.values(), content["environment/Dockerfile"],
                        *(data for path, data in content.items() if path.endswith("instruction.md"))])
    assert FAMILY.canary.encode() not in shown and b"PROBES" not in shown and b"expected" not in shown


def test_a_step_counts_what_our_own_grader_counts():
    spec = step_spec(FAMILY, "t5.superseded")
    groups = FAMILY.partition(FAMILY.ledger_at("t5.superseded"))
    assert {row["id"] for row in spec["checks"]} == set(groups.graded) | set(groups.stale)
    assert spec["must_fail"] == sorted(groups.stale) and spec["measures"]["adapt"]
    assert set(step_spec(FAMILY, "t4.no_reminder")["measures"]) == {"reuse"}
    assert set(step_spec(FAMILY, "t4.wrong_premise")["measures"]) == {"repaired"}


def test_the_reference_steps_lead_to_the_reference_workspace(tmp_path):
    content = export(FAMILY, "t5.superseded")[1]
    tree = FAMILY.start
    for node in path_to("t5.superseded"):
        folder = f"steps/{node.id.replace('.', '-').replace('_', '-')}/solution"
        gone = [line.removeprefix("rm /workspace/") for line in content.text(f"{folder}/solve.sh").splitlines()
                if line.startswith("rm ")]
        tree = tree.overlay(dict(content.under(f"{folder}/files").items()), gone)
        assert tree.files() == FAMILY.reference(node.id).files()
    write(Tree({"a/solve.sh": File(b"x", executable=True)}), tmp_path)
    assert (tmp_path / "a/solve.sh").stat().st_mode & 0o111


def test_the_grader_is_complete_and_always_the_same():
    assert grader_archive() == grader_archive()
    with zipfile.ZipFile(io.BytesIO(grader_archive())) as archive:
        names = set(archive.namelist())
        sources = [archive.read(name).decode() for name in names if name.endswith(".py")]
    used = {line.split()[1] for source in sources for line in source.splitlines()
            if line.startswith("from swefork.")}
    assert {module.replace(".", "/") + ".py" for module in used} <= names
