"""Nothing goes to main that would fail on GitHub: the hook before a push runs the same checks on a clean copy."""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import time
import tomllib
from pathlib import Path

import pytest
from test_keyscan import ROOT, git, repo  # noqa: F401  (repo is a fixture)

# Stands in for the checks inside a clean copy. It notes what it sees and fails if the file note.txt asks for it.
CHECKS = """cd "$(dirname "$0")/.."
mkdir -m 555 closed
if touch closed/file 2> /dev/null; then ONLY_HERE="the rights of root"; fi
echo "$1: $(cat note.txt) | $PWD | $$ | $(git status --short | wc -l) changed, ${ONLY_HERE:-nothing else}" >> "$SEEN"
case "$1: $(cat note.txt)" in
  "$1: $1 is broken") exit 1 ;;
  "unit: only containers goes on") until grep -q containers: "$SEEN"; do sleep 0.1; done; exit 1 ;;
  "containers: only containers goes on") exec sleep 300 ;;
esac
"""
# GitHub reports a mistake in this file as a failed run. So check every change of it, then put the new digest here:
#   docker run --rm --volume "$PWD:/repo:ro" --workdir /repo rhysd/actionlint:latest
WORKFLOW, DIGEST = ROOT / ".github/workflows/tests.yml", "87026f8820c6088a"
# Stands in for docker and curl, so that no test asks a real service.
SERVICE = """[ ! -e "$DOWN/${0##*/}" ] || exit 1
echo '{"name":"Actions","status":"'$(cat "$DOWN/status")'","updated_at":""}'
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


@pytest.mark.parametrize(("source", "end", "subjects"), [
    ("main", "0", ["base", "later"]), ("main", "1", ["base", "later"]), ("HEAD@{0 days ago}", "1", ["base", "later"]),
    ("the commit", "1", ["base"])])
def test_what_is_committed_during_the_check_has_to_pass_as_well(repo: Path, tmp_path: Path, source, end, subjects):  # noqa: F811
    """Over HTTPS, Git would send it along, because it looks up the name of a branch again after the hook."""
    remote, script = tmp_path / "remote.git", repo / "scripts/ci.sh"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    script.write_text('subject=$(git log -1 --format=%s "$2"); echo "$subject" >> "$0.log"\n'
                      f'if [ "$subject" = base ]; then git commit -q --allow-empty -m later; else exit {end}; fi\n')
    if source == "the commit":
        source = git(repo, "rev-parse", "main").stdout.strip()
    done = git(repo, "push", str(remote), f"{source}:refs/heads/main")
    assert (repo / "scripts/ci.sh.log").read_text().split() == subjects
    assert (done.returncode == 0) == (len(subjects) == 1 or end == "0"), done.stderr


@pytest.fixture
def check(repo: Path, tmp_path: Path):  # noqa: F811
    """Runs the real script before a push. The commit holds the stand-in, so only that runs in the clean copy."""
    seen = tmp_path / "seen"
    seen.touch()
    script, python = repo / "scripts/ci.sh", repo / ".venv/bin/python"
    python.parent.mkdir(parents=True)
    python.write_text('#!/bin/sh\nmkdir -p "$3/bin"\n')  # A real environment takes some seconds.
    python.chmod(0o755)
    script.write_text(CHECKS.replace("$SEEN", str(seen)))
    (repo / "note.txt").write_text("fine")
    git(repo, "add", "-A")
    assert git(repo, "commit", "-q", "-m", "stand-in").returncode == 0
    script.write_bytes((ROOT / "scripts/ci.sh").read_bytes())
    down = tmp_path / "down"
    down.mkdir()
    (down / "status").write_text("operational")
    for name in ("docker", "curl"):
        (tmp_path / "bin").mkdir(exist_ok=True)
        (tmp_path / "bin" / name).write_text("#!/bin/sh\n" + SERVICE.replace("$DOWN", str(down)))
        (tmp_path / "bin" / name).chmod(0o755)
    (repo / "note.txt").write_text("unit is broken")  # Not committed, so it must not matter.

    def run() -> tuple[bool, list[str]]:
        env = os.environ | {"TMPDIR": str(tmp_path), "GIT_INDEX_FILE": str(tmp_path / "another"), "ONLY_HERE": "a word",
                            "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}"}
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
    assert all(str(repo) not in line and line.endswith("| 0 changed, nothing else") for line in seen), seen
    assert check() == (True, []), "what has passed is remembered"

    for part in ("containers", "unit"):
        commit(repo, "note.txt", f"{part} is broken")
        for _ in range(2):
            passed, seen = check()
            assert not passed and seen, "what has failed is not"


def test_nothing_is_pushed_while_a_service_is_down_that_a_run_needs(check, tmp_path: Path) -> None:
    down = tmp_path / "down"
    (down / "docker").touch()
    passed, seen = check()
    assert not passed and len(seen) == 2
    (down / "docker").rename(down / "curl")
    assert check() == (False, []), "but what has passed is remembered"
    (down / "curl").unlink()
    (down / "status").write_text("major_outage")
    assert check() == (False, [])
    (down / "status").write_text("operational")
    assert check() == (True, [])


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


def test_programs_that_github_may_not_have_cannot_be_started() -> None:
    with pytest.raises(FileNotFoundError, match="GitHub"):
        subprocess.run(["tmux", "-V"], check=False)


def test_github_runs_the_same_script_and_fixed_versions() -> None:
    workflow = WORKFLOW.read_bytes()
    assert hashlib.sha256(workflow).hexdigest().startswith(DIGEST), "read the comment at DIGEST"
    assert re.findall(rb"- run: (.*)", workflow) == [b"bash scripts/ci.sh unit", b"bash scripts/ci.sh containers"]
    assert all(os.access(hook, os.X_OK) for hook in (ROOT / ".githooks").iterdir()), "Git would ignore it"
    lines = [line for line in (ROOT / "constraints.txt").read_text().splitlines() if not line.startswith("#")]
    tools = tomllib.loads((ROOT / "pyproject.toml").read_text())["build-system"]["requires"]
    assert lines and all(re.fullmatch(r"[\w.-]+==[\w.]+", line) for line in lines + tools)
