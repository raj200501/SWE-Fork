"""What a person sees who mistypes something, or works in a fresh clone."""
from __future__ import annotations

import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

from swefork import cli, controls, families, grading, mutation, validate
from swefork.judges import Verdict
from swefork.llm.costs import CostLedger
from swefork.sandbox import docker
from swefork.trajectory import NODES
from swefork.util.jsonio import append_line, read_json, read_lines, write_json


@pytest.fixture
def clone(tmp_path, monkeypatch):
    """A repository without any local state."""
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "VAR", tmp_path / "var")
    return tmp_path


@pytest.mark.parametrize(("command", "says"), [
    (["check-dir", "helpdesk_portal", "t1", "/no/such/folder"], "/no/such/folder is not a folder"),
    (["check-dir", "helpdesk", "t1", "/"], "no such family: ['helpdesk']"),
    (["show", "shakdown", "t1"], "no turns are stored under 'shakdown'; there are: pilot-v1, played"),
    (["second-look", "shakdown", "hand-out", "/tmp/x"], "no turns are stored under 'shakdown'"),
    (["figures", "nothing"], "no such figures: nothing; there are: episode, ")])
def test_a_wrong_name_gets_one_clear_line(clone, capsys, command, says):
    for folder in ("results/live/pilot-v1", "results/live/empty", "var/play/played"):
        (clone / folder / ("" if folder.endswith("empty") else "attempts")).mkdir(parents=True)
    assert cli.main(command) != 0
    said = capsys.readouterr()
    assert said.err.startswith(says) and said.err.count("\n") == 1 and not said.out


def test_an_unknown_turn_is_noticed_before_any_container_starts(capsys):
    with pytest.raises(SystemExit):
        cli.main(["check-dir", "helpdesk_portal", "t4", "/"])
    assert "t4.no_reminder" in capsys.readouterr().err


def test_an_open_detail_is_not_given_away(tmp_path, capsys, monkeypatch):
    """The name of its check, such as ``order.open_first``, would say what nobody has told."""
    family, = families.load_families(cli.FAMILIES, ["helpdesk_portal"])
    detail, = family.partition(family.ledger_at("t4.no_reminder")).inaccessible
    monkeypatch.setattr(grading, "observe_hidden", lambda family, workspace: {})
    monkeypatch.setattr(grading, "verdicts_for", lambda family, observations: {
        name: Verdict(name, name != detail, "ok") for name in family.checks})
    (tmp_path / "README.md").write_text("x")
    assert cli.main(["check-dir", "helpdesk_portal", "t4.no_reminder", str(tmp_path)]) == 0
    said = capsys.readouterr().out
    assert "checks are right at t4.no_reminder\nNot counted: 1 about a detail" in said and detail not in said


def test_a_handout_holds_what_an_agent_gets(tmp_path, capsys):
    family, = families.load_families(cli.FAMILIES, ["helpdesk_portal"])
    command, target = ["handout", "helpdesk_portal", str(tmp_path / "new")], tmp_path / "new"
    assert cli.main(command) == 0
    files = {path.relative_to(target / "workspace").as_posix(): path.read_bytes()
             for path in (target / "workspace").rglob("*") if path.is_file()}
    assert files == family.start_with_git.files() and not any(family.canary.encode() in data for data in files.values())
    assert {path.stem for path in (target / "messages").iterdir()} == set(NODES)
    assert (target / "messages" / "t4.no_reminder.md").read_text() == family.message("t4.no_reminder") + "\n"
    assert cli.main(command) == 2 and "Name a new folder" in capsys.readouterr().err, "old messages would mislead"


def test_families_become_tasks_for_harbor(tmp_path, capsys):
    assert cli.main(["export-harbor", str(tmp_path), "helpdesk_portal"]) == 0
    made = sorted(path.name for path in tmp_path.iterdir())
    assert len(made) == 5 and all(name.startswith("helpdesk") for name in made)
    assert all((tmp_path / name / "task.toml").is_file() for name in made)
    assert capsys.readouterr().out == "helpdesk_portal: 5 tasks\n"


def test_controls_run_in_a_fresh_clone(clone, capsys, monkeypatch):
    monkeypatch.setattr(docker, "remove_leftovers", lambda: 0)
    monkeypatch.setattr(controls, "run_controls", lambda family, folder, parallel: {"rows": [
        {"as_expected": folder.is_dir(), "policy": "null", "turn": "t1", "problem": None}]})
    assert cli.main(["controls", "helpdesk_portal"]) == 0
    assert "1 of 1 turns graded as declared" in capsys.readouterr().out


def test_control_runs_clean_up_after_one_that_was_killed(tmp_path):
    ended = subprocess.Popen(["sleep", "0"])
    ended.wait()
    for folder in (f"controls-{ended.pid}-a", "controls-b", f"controls-{os.getpid()}-c", "checkouts"):
        (tmp_path / folder / "states").mkdir(parents=True)
    with controls.working_folder(tmp_path) as own:
        assert Path(own).is_dir()
        left = {path.name for path in tmp_path.iterdir()} - {Path(own).name}
    assert left == {f"controls-{os.getpid()}-c", "checkouts"}, "a run that still works keeps its folder"
    assert not Path(own).exists()


@pytest.mark.parametrize("command", [["validate"], ["validate", "--isolated"], ["mutation"]])
def test_long_work_says_that_it_has_begun(capsys, monkeypatch, command):
    def work(family, *args, **options):
        assert capsys.readouterr().err.startswith(f"{family.slug}: ")
        raise families.FamilyError("stopped here")

    monkeypatch.setattr(validate, "validate", work)
    monkeypatch.setattr(mutation, "mutation_test", work)
    assert cli.main([*command, "helpdesk_portal"]) != 0


def test_only_the_collecting_machine_writes_the_ledger(clone, capsys):
    target = clone / "results" / "ledger.json"
    assert cli.main(["ledger"]) == 0 and read_json(target)["total"]["requests"] == 0
    stored = read_json(target)
    stored["total"]["requests"] = 3108
    write_json(target, stored)
    assert cli.main(["ledger"]) == 1 and read_json(target) == stored
    assert "covers more requests than this machine has made" in capsys.readouterr().err
    assert CostLedger(clone / "var" / "calls.sqlite3").summary()["total"]["requests"] == 0


def test_output_may_be_cut_off(monkeypatch):
    class Closed(io.StringIO):
        def fileno(self) -> int:
            return 99

        def write(self, text: str) -> int:
            raise BrokenPipeError

    monkeypatch.setattr(sys, "stdout", Closed())
    monkeypatch.setattr(cli.os, "dup2", lambda new, old: None)
    monkeypatch.setattr(cli, "cmd_verify_claims", lambda args: print("x"))
    assert cli.main(["verify-claims"]) == 1


def test_a_log_keeps_every_character(tmp_path):
    said = {"error": "a\u2028b\u2029c\u0085d\r\ne"}  # Text, unlike bytes, would break into lines at all of these.
    append_line(tmp_path / "events.jsonl", said)
    append_line(tmp_path / "events.jsonl", said)
    assert read_lines(tmp_path / "events.jsonl") == [said, said]
