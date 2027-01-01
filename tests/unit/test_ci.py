"""Nothing goes to main that would fail on GitHub: the hook before a push runs the same checks on a clean copy."""
from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

import pytest
from test_keyscan import ROOT, git, repo  # noqa: F401  (repo is a fixture)

# Stands in for the checks inside a clean copy. It notes what it sees and fails if the file note.txt asks for it.
CHECKS = """cd "$(dirname "$0")/.."
echo "$1: $(cat note.txt) | $PWD | $$ | $(git status --short | wc -l) changed" >> "$SEEN"
case "$1: $(cat note.txt)" in
  "$1: $1 is broken") exit 1 ;;
  "unit: only containers goes on") until grep -q containers: "$SEEN"; do sleep 0.1; done; exit 1 ;;
  "containers: only containers goes on") exec sleep 300 ;;
esac
"""


def test_a_push_to_main_waits_for_the_checks(repo: Path, tmp_path: Path) -> None:  # noqa: F811
    remote, log = tmp_path / "remote.git", repo / "scripts/ci.sh.log"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))

    refused = git(repo, "push", "origin", "main", env={"CHECKS_END_WITH": "1"})
    assert refused.returncode != 0 and git(remote, "branch", "--list").stdout == ""
    assert git(repo, "push", "origin", "main:other", env={"CHECKS_END_WITH": "1"}).returncode == 0
    git(repo, "tag", "v1")
    assert git(repo, "push", "origin", "v1", env={"CHECKS_END_WITH": "1"}).returncode == 0
    assert git(repo, "push", "origin", "--delete", "other", env={"CHECKS_END_WITH": "1"}).returncode == 0

    git(repo, "checkout", "-q", "-b", "topic")
    assert git(repo, "commit", "-q", "--allow-empty", "-m", "topic").returncode == 0
    assert git(repo, "push", "origin", "topic:main", "topic").returncode == 0
    asked = [git(repo, "rev-parse", name).stdout.strip() for name in ("main", "topic")]
    assert log.read_text().splitlines() == [f"push {commit}" for commit in asked], "only main, and the right commit"


@pytest.fixture
def check(repo: Path, tmp_path: Path):  # noqa: F811
    """Runs the real script before a push. The commit holds the stand-in, so only that runs in the clean copy."""
    seen = tmp_path / "seen"
    seen.touch()
    script, python = repo / "scripts/ci.sh", repo / ".venv/bin/python"
    python.parent.mkdir(parents=True)
    python.write_text('#!/bin/sh\nmkdir -p "$3/bin"\n')  # A real environment takes some seconds.
    python.chmod(0o755)
    script.write_text(CHECKS)
    (repo / "note.txt").write_text("fine")
    git(repo, "add", "-A")
    assert git(repo, "commit", "-q", "-m", "stand-in").returncode == 0
    script.write_bytes((ROOT / "scripts/ci.sh").read_bytes())
    (repo / "note.txt").write_text("unit is broken")  # Not committed, so it must not matter.

    def run() -> tuple[bool, list[str]]:
        env = os.environ | {"SEEN": str(seen), "TMPDIR": str(tmp_path), "GIT_INDEX_FILE": str(tmp_path / "another")}
        before = len(seen.read_text().splitlines())
        done = subprocess.run(["bash", str(script), "push"], env=env, capture_output=True, text=True, check=False,
                              timeout=100)
        assert not list(tmp_path.glob("tmp.*")), "the clean copies are removed"
        return done.returncode == 0, sorted(seen.read_text().splitlines()[before:])
    return run


def commit(repo: Path, name: str, text: str) -> None:  # noqa: F811
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text(text)
    git(repo, "add", name)
    assert git(repo, "commit", "-q", "-m", name, "--", name).returncode == 0


def test_the_commit_is_checked_in_a_clean_copy_and_only_once(repo: Path, check) -> None:  # noqa: F811
    passed, seen = check()
    assert passed and [line.split(" | ")[0] for line in seen] == ["containers: fine", "unit: fine"]
    assert all(str(repo) not in line and line.endswith("| 0 changed") for line in seen), seen
    assert check() == (True, []), "what has passed is remembered"

    for part in ("containers", "unit"):
        commit(repo, "note.txt", f"{part} is broken")
        for _ in range(2):
            passed, seen = check()
            assert not passed and seen, "what has failed is not"


def is_running(pid: str) -> bool:
    try:
        state = Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0]
    except OSError:
        return False
    return state != "Z"  # It has ended, but its parent has not taken note yet.


def test_a_part_that_fails_stops_the_other_one(repo: Path, check) -> None:  # noqa: F811
    commit(repo, "note.txt", "only containers goes on")
    passed, seen = check()
    assert not passed and len(seen) == 2
    end = time.monotonic() + 60  # Much less than the other part would take. A busy machine may need some of it.
    while any(is_running(line.split(" | ")[2]) for line in seen):
        assert time.monotonic() < end, seen
        time.sleep(0.05)


def test_live_results_are_only_checked_together_with_the_paper(repo: Path, check) -> None:  # noqa: F811
    assert check()[0]
    commit(repo, "results/live/pilot/1.json", "{}")
    assert check() == (True, [])
    commit(repo, "paper/report.md", "# Paper")
    assert len(check()[1]) == 2
    commit(repo, "results/live/pilot/2.json", "{}")
    assert len(check()[1]) == 2


def test_github_runs_the_same_script_and_fixed_versions() -> None:
    workflow = (ROOT / ".github/workflows/tests.yml").read_text()
    assert re.findall(r"- run: (.*)", workflow) == ["bash scripts/ci.sh unit", "bash scripts/ci.sh containers"]
    lines = [line for line in (ROOT / "constraints.txt").read_text().splitlines() if not line.startswith("#")]
    assert lines and all(re.fullmatch(r"[\w.-]+==[\w.]+", line) for line in lines)
