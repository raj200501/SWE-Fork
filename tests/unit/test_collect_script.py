"""scripts/collect.sh keeps an experiment on the code it began with, and starts it again only if that can help."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from test_keyscan import ROOT, git

from swefork.util.jsonio import append_line

PLAN = "configs/experiments/plan.json"
# Stands in for python: it notes with which code and options it was started, and ends as the next line of "ends" says.
RUN = """#!/usr/bin/env bash
echo "$(cat "$PYTHONPATH/swefork/code.txt") $*" >> "$NOTES/started"
end=$(head -n 1 "$NOTES/ends")
sed -i 1d "$NOTES/ends"
exit "$end"
"""


class Project:
    def __init__(self, folder: Path) -> None:
        self.root, self.notes = folder / "project", folder / "notes"
        self.checkout, self.live = self.root / "var/checkouts/plan", self.root / "results/live/plan"
        for name, text in (("src/swefork/code.txt", "first"), (PLAN, "{}"), ("fixtures/families/one.txt", "x"),
                           (".gitignore", "/var/\n/.venv/\n"), (".venv/bin/python", RUN)):
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        (self.root / ".venv/bin/python").chmod(0o755)
        (self.root / "scripts").mkdir()
        shutil.copy(ROOT / "scripts/collect.sh", self.root / "scripts")
        self.notes.mkdir()
        (folder / "bin").mkdir()
        (folder / "bin/sleep").write_text('#!/bin/sh\necho "$1" >> "$NOTES/waited"\n')
        (folder / "bin/sleep").chmod(0o755)
        self.env = os.environ | {"NOTES": str(self.notes), "PATH": f"{folder / 'bin'}:{os.environ['PATH']}"}
        git(self.root, "init", "-q", "-b", "main")
        self.first = self.commit("first")

    def commit(self, code: str) -> str:
        (self.root / "src/swefork/code.txt").write_text(code)
        git(self.root, "add", "-A")
        done = git(self.root, "-c", "user.name=x", "-c", "user.email=x@example.org", "commit", "-q", "-m", code)
        assert done.returncode == 0, done.stderr
        return git(self.root, "rev-parse", "HEAD").stdout.strip()

    def collect(self, *options: str, ends: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess[str]:
        (self.notes / "ends").write_text("".join(f"{end}\n" for end in ends))
        for name in ("started", "waited"):
            (self.notes / name).write_text("")
        return subprocess.run(["bash", "scripts/collect.sh", PLAN, *options], cwd=self.root, env=self.env,
                              capture_output=True, text=True, check=False, timeout=60)

    def noted(self, name: str) -> list[str]:
        return (self.notes / name).read_text().splitlines()


@pytest.fixture
def project(tmp_path: Path) -> Project:
    return Project(tmp_path)


def test_later_commits_do_not_change_what_is_measured(project: Project) -> None:
    run = f"-m swefork.cli run var/checkouts/plan/{PLAN}"
    assert project.collect().returncode == 0 and project.noted("started") == [f"first {run}"]
    append_line(project.live / "events.jsonl", {"kind": "started", "commit": project.first, "code": "x"})
    append_line(project.live / "events.jsonl", {"kind": "stopped", "commit": "not a start"})
    assert (project.checkout / "results/live/plan/events.jsonl").read_bytes(), "results lie in the main folder"
    assert (project.checkout / "var").resolve() == project.root / "var", "and so do queue and call ledger"

    project.commit("second")
    project.collect()
    assert project.noted("started") == [f"first {run}"]
    shutil.rmtree(project.checkout)  # As if the machine had been lost. Results come back with the clone.
    project.collect()
    assert project.noted("started") == [f"first {run}"], "the commit of the last start counts"
    assert (project.live / "events.jsonl").exists()

    shutil.rmtree(project.checkout)
    project.collect("--accept-new-code")
    assert project.noted("started") == [f"second {run} --accept-new-code"]


def test_the_first_start_needs_committed_code(project: Project) -> None:
    (project.root / "src/swefork/code.txt").write_text("not committed")
    done = project.collect()
    assert done.returncode == 2 and "src/swefork/code.txt" in done.stderr and not project.noted("started")
    project.commit("committed")
    assert project.collect().returncode == 0
    (project.root / "src/swefork/code.txt").write_text("work goes on here")
    assert project.collect().returncode == 0 and project.noted("started")[0].startswith("committed ")


def test_it_starts_again_only_if_that_can_help(project: Project) -> None:
    """4 means that turns are left; anything unknown is a crash. cmd_run in cli.py describes the numbers."""
    assert project.collect(ends=(4, 1, 137, 0)).returncode == 0
    assert project.noted("waited") == ["1800", "60", "60"] and len(project.noted("started")) == 4
    for end in (0, 2, 3, 130):
        assert project.collect(ends=(end, 0)).returncode == end
        assert len(project.noted("started")) == 1 and not project.noted("waited")
