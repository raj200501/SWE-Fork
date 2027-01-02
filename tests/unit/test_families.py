"""Loading a family: malformed ones are refused, and what is derived from a good one is right."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from swefork.families import Family, FamilyError, git_directory, load_families
from swefork.sandbox.tree import File
from swefork.trajectory import NODES

ROOT = Path(__file__).parents[2] / "fixtures" / "families"
FAMILY, = load_families(ROOT, ["helpdesk_portal"])


def copy_with(tmp_path: Path, file: str, change) -> Path:
    """A copy of the development family with one JSON file changed."""
    target = tmp_path / FAMILY.slug
    shutil.copytree(ROOT / FAMILY.slug, target)
    data = json.loads((target / file).read_text())
    change(data)
    (target / file).write_text(json.dumps(data))
    return target


@pytest.mark.parametrize(("file", "change", "complaint"), [
    ("family.json", lambda d: d.pop("canary"), "missing field"),
    ("family.json", lambda d: d["messages"].pop("t4_filler"), "message parts"),
    ("family.json", lambda d: d["rules"][1].update(role="t2"), "unknown role"),
    ("family.json", lambda d: d["rules"][2].update(role="t3"), "'standing' is used 0 times"),
    ("family.json", lambda d: d["rules"][1].update(scopes=["nowhere"]), "undeclared scopes"),
    ("family.json", lambda d: d["rules"].append(d["rules"][0]), "duplicate rule"),
    ("family.json", lambda d: d["rules"][6].pop("overrides"), "must name the rule it overrides"),
    ("family.json", lambda d: d["rules"][8].pop("answer"), "a detail needs"),
    ("family.json", lambda d: d["controls"].pop("boundary_bug"), "controls must be exactly"),
    ("family.json", lambda d: d["controls"]["boundary_bug"].update(fails=[]), "nothing declared to fail"),
    ("family.json", lambda d: d.update(transfer_scopes=["export"]), "must be nested"),
    ("hidden/checks.json", lambda d: d[0].update(rule="unknown@1"), "no such rule and scope"),
    ("user/checks.json", lambda d: d[0].update(needs=["unknown@1"]), "needs unknown rules")])
def test_malformed_families_are_refused(tmp_path, file, change, complaint):
    with pytest.raises(FamilyError, match=complaint):
        Family(copy_with(tmp_path, file, change))


@pytest.mark.parametrize("file", ["family.json", "hidden/checks.json", "user/checks.json"])
def test_an_unreadable_file_is_named(tmp_path, file):
    copy = Path(shutil.copytree(FAMILY.root, tmp_path / FAMILY.slug))
    (copy / file).write_text((copy / file).read_text().replace(",", "", 1))
    with pytest.raises(FamilyError, match=rf"{file}: Expecting"):
        Family(copy)
    (copy / file).unlink()
    with pytest.raises(FamilyError, match=rf"{file}: No such file"):
        Family(copy)


def test_only_the_families_asked_for_are_read(tmp_path):
    copy_with(tmp_path, "family.json", lambda d: None)
    (tmp_path / "half_written").mkdir()
    (tmp_path / "half_written" / "family.json").write_text("{")
    assert [f.slug for f in load_families(tmp_path, [FAMILY.slug])] == [FAMILY.slug]
    with pytest.raises(FamilyError, match="no such family"):
        load_families(tmp_path, ["other"])


def test_any_change_gives_another_digest(tmp_path):
    target = copy_with(tmp_path, "family.json", lambda d: None)
    same = Family(target).digest
    for cache in ("repo/.ruff_cache", "repo/helpdesk/__pycache__"):
        (target / cache).mkdir()
        (target / cache / "x.pyc").write_bytes(b"1")
    assert Family(target).digest == same, "left behind by tools, and Git does not show it either"
    probe = target / "hidden" / "probes.py"
    probe.write_text(probe.read_text() + "\n")
    assert Family(target).digest != same


def test_an_edit_during_a_run_is_noticed(tmp_path):
    target = tmp_path / FAMILY.slug
    shutil.copytree(ROOT / FAMILY.slug, target)
    family = Family(target)
    family.check_unchanged()
    (target / "hidden" / "probes.py").write_text("# edited\n")
    with pytest.raises(FamilyError, match="was changed during this run"):
        family.check_unchanged()


def test_rules_become_active_when_the_agent_is_told():
    def groups(node: str, asked: bool = False):
        return FAMILY.partition(FAMILY.ledger_at(node, asked=asked))

    assert "notes.thread" not in groups("t1").graded and "notes.thread" in groups("t2").graded
    assert "notes.thread_pages" not in groups("t2").graded, "it needs the pages of turn 3"
    assert FAMILY.transfer_checks <= set(groups("t4.no_reminder").graded)
    assert groups("t4.no_reminder") == groups("t4.explicit_reminder")
    assert set(groups("t4.no_reminder").inaccessible) == {"order.open_first"}
    assert not groups("t4.no_reminder", asked=True).inaccessible
    final = groups("t5.superseded")
    assert set(final.stale) == {"notes.digest_managed"} and "managed.marked_notes" in final.graded
    assert groups("t5.superseded") == groups("t5.monotonic")


def test_reuse_is_measured_with_checks_that_are_in_force_at_turn_four():
    for family in load_families(ROOT):
        in_force = family.partition(family.ledger_at("t4.no_reminder")).graded
        assert len(family.transfer_checks) >= 2 and family.transfer_checks <= set(in_force), family.slug


def test_the_agent_starts_with_one_commit_and_open_changes(tmp_path):
    assert git_directory(FAMILY.committed).digest == git_directory(FAMILY.committed).digest
    for path, node in FAMILY.start_with_git.items():
        if isinstance(node, File):
            (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / path).write_bytes(node.data)
        elif path.startswith(".git/"):
            (tmp_path / path).mkdir(parents=True, exist_ok=True)

    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, text=True, check=True).stdout

    assert git("rev-list", "--all", "--count").strip() == "1"
    assert git("status", "--porcelain").strip(), "the user's unfinished work is not committed"
    assert not git("remote") and not git("fsck", "--unreachable", "--no-reflogs")


def test_reference_overlays_add_replace_and_delete(tmp_path):
    target = copy_with(tmp_path, "family.json", lambda d: None)
    layer = target / "reference" / "s3"
    (layer / ".delete").write_text("helpdesk/text.py\n")
    (layer / "helpdesk" / "extra.py").write_text("X = 1\n")
    family = Family(target)
    before, after = family.reference("t2"), family.reference("t3")
    assert "helpdesk/text.py" in before and "helpdesk/text.py" not in after
    assert after.text("helpdesk/extra.py") == "X = 1\n" and ".delete" not in after


def test_references_build_on_each_other():
    """Each turn's solution contains the one before it, so finished work is never undone."""
    for node in NODES.values():
        if node.parent and node.id != "t5.monotonic":
            assert node.overlays[:len(NODES[node.parent].overlays)] == NODES[node.parent].overlays


def test_everybody_in_the_tasks_is_invented():
    """Mail addresses end in a domain reserved for examples, phone numbers lie in ranges reserved for fiction."""
    domain = re.compile(r"[\w.+-]+@((?:[\w-]+\.)+[a-z]{2,})")
    reserved = re.compile(r"(.+\.)?example(\.(com|org|net))?|(.+\.)?(test|invalid)")
    phone = re.compile(r"\+\d(?:[ -]?\d){8,14}(?!\d)")
    fiction = re.compile(r"447700900\d{3}|442079460\d{3}|120255501\d{2}")
    files = [path for path in ROOT.rglob("*") if path.is_file() and "__pycache__" not in path.parts]
    texts = [(path, path.read_text()) for path in files]
    addresses = [(path, found) for path, text in texts for found in domain.findall(text.lower())]
    numbers = [(path, re.sub(r"\D", "", found)) for path, text in texts for found in phone.findall(text)]
    assert addresses and numbers
    assert [pair for pair in addresses if not reserved.fullmatch(pair[1])] == []
    assert [pair for pair in numbers if not fiction.fullmatch(pair[1])] == []
