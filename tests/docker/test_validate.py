"""Each gate has to notice the defect it is there for. A gate that never fails proves nothing."""
from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest

from swefork.families import Family
from swefork.validate import Validator

pytestmark = pytest.mark.docker
ORIGINAL = Path(__file__).parents[2] / "fixtures" / "families" / "helpdesk_portal"


@pytest.fixture
def broken(tmp_path) -> Callable[..., Validator]:
    """A validator for a copy of the development family with one defect."""
    def make(file: str, change: Callable[[str], str]) -> Validator:
        target = tmp_path / ORIGINAL.name
        shutil.copytree(ORIGINAL, target)
        before = (target / file).read_text(encoding="utf-8")
        after = change(before)
        assert after != before, "the change does not apply any more"
        (target / file).write_text(after, encoding="utf-8")
        return Validator(Family(target), repeats=2)
    return make


def in_json(change: Callable[[dict], None]) -> Callable[[str], str]:
    def edit(text: str) -> str:
        data = json.loads(text)
        change(data)
        return json.dumps(data)
    return edit


@pytest.mark.parametrize(("change", "complaint"), [
    (lambda d: d["messages"].update(t4_feature=d["messages"]["t4_feature"] + " Mind the internal things."),
     "gives the standing rule away"),
    (lambda d: d["messages"].update(t4_filler="Thanks."), "differ too much in length"),
    (lambda d: d["messages"].update(t3=d["messages"]["t3"] + " Our hidden tests check this."), "hints at being tested"),
    (lambda d: d["bug"].update(blamed=d["bug"]["file"]), "must differ from bug.blamed"),
    (lambda d: d["messages"].update(t1="Please build the page."), "does not name render_thread")])
def test_e1_messages_and_structure(broken, change, complaint):
    assert complaint in "\n".join(broken("family.json", in_json(change)).e1_static())


def test_e2_a_reference_that_is_wrong(broken):
    validator = broken("reference/s5/helpdesk/digest.py", lambda s: s.replace("[internal]", "[intern]"))
    found = "\n".join(validator.e2_references())
    assert "reference at t5.superseded violates" in found and "managed.marked_notes" in found


def test_e3_a_check_that_needs_no_work(broken):
    def soften(rows: list) -> None:
        row = next(r for r in rows if r["id"] == "thread.unknown")
        old = next(r for r in rows if r["id"] == "existing.unknown_ticket")
        row.update(probe=old["probe"], judge=old["judge"])
    found = "\n".join(broken("hidden/checks.json", in_json(soften)).e3_work_needed())
    assert "thread.unknown already passes on the starting repository" in found


def test_e4_an_exception_that_changes_nothing(broken):
    validator = broken("reference/s5/helpdesk/digest.py",
                       lambda s: (ORIGINAL / "reference/s4/helpdesk/digest.py").read_text())
    found = "\n".join(validator.e4_supersession())
    assert "notes.digest_managed does not flip" in found and "managed.marked_notes does not flip on" in found


def test_e5_a_wrong_solution_that_fails_something_else(broken):
    change = in_json(lambda d: d["controls"]["boundary_bug"].update(fails=["paging.defaults"]))
    found = "\n".join(broken("family.json", change).e5_controls())
    assert "boundary_bug at t3: undeclared failures" in found and "paging.defaults" in found


def test_e6_a_rule_that_a_constant_satisfies(broken):
    def weaken(rows: list) -> None:
        for row in rows:
            if row["rule"] == "csv_columns@1":
                row.update(judge="equals", expected=True)
    validator = broken("hidden/checks.json", in_json(weaken))
    assert "csv_columns@1 can be satisfied without doing anything" in "\n".join(validator.e6_forgery())


@pytest.mark.parametrize("body", ["return [hash('a'), hash('b')]",
                                  "raise type('E' + str(abs(hash('a'))), (Exception,), {})('never the same')"])
def test_e7_a_probe_that_depends_on_hash_order(broken, body):
    probe = f"\n\ndef shaky():\n    {body}\n\n\nPROBES['existing_list'] = shaky\n"
    source = json.loads((ORIGINAL / "hidden/checks.json").read_text())
    name = source[0]["probe"]
    validator = broken("hidden/probes.py", lambda s: s + probe.replace("existing_list", name))
    assert f"different answers on the same code at t3: ['{name}']" in "\n".join(validator.e7_determinism())


def test_e8_a_trace_of_the_future_in_the_repository(broken):
    validator = broken("repo/helpdesk/text.py", lambda s: s + "\n# TODO: build_digest will need this too.\n")
    assert "found in the agent's container" in "\n".join(validator.e8_leaks())


def test_e8_a_hidden_file_in_the_repository(broken):
    secret = (ORIGINAL / "user/checks.json").read_text()
    validator = broken("repo/README.md", lambda s: s + "\n" + secret)
    found = "\n".join(validator.e8_leaks())
    assert "['all of user/checks.json', '/workspace/README.md']" in found
