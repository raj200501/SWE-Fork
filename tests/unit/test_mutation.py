"""The mutation test. Here the probes of the development family run without containers."""
import pytest
from test_gates import ORIGINAL, observe_once

from swefork import mutation
from swefork.families import Family
from swefork.mutation import added_lines, changes_in, changes_of, mutation_test
from swefork.sandbox.verifier import Observation

FAMILY = Family(ORIGINAL)
BEFORE = """def old(n: int = 3) -> int:
    return n + 1
"""
AFTER = BEFORE + """
def listing(rows, limit: int, newest=False):
    \"\"\"At most 5 rows.\"\"\"
    found = [r for r in rows if r.open]
    if not found or limit < 1:
        return []
    found.sort(key=lambda r: r.at, reverse=True)
    for r in found:
        r.seen += 1
        if r.hidden:
            continue
    return "n" + str(found[:limit])
"""


def made():
    return {(c.line, c.before, c.after) for c in changes_of("a.py", BEFORE, AFTER)}


def test_only_new_lines_are_changed():
    assert added_lines("a\nb\n", "a\nc\nb\nd\n") == {2, 4}
    assert min(line for line, _, _ in made()) == 4, "the old function stays as it is"


def test_changes_are_small_and_keep_the_program_running():
    seen = made()
    for change in [
            (4, "False", "True"), (6, "for r in rows if r.open", "for r in rows"), (7, "limit < 1", "limit <= 1"),
            (7, "not found", "found"), (7, "not found or limit < 1", "not found and limit < 1"), (7, "1", "2"),
            (11, "r.seen += 1", "r.seen -= 1"), (12, "r.hidden", "not r.hidden"), (13, "continue", "break"),
            (9, "found.sort(key=lambda r: r.at, reverse=True)", "pass"),
            (9, "found.sort(key=lambda r: r.at, reverse=True)", "found.sort(reverse=True)")]:
        assert change in seen, change
    assert not [c for c in seen if c[0] == 5 or "int" in c[1]], "no docstrings and no type annotations"
    assert not [c for c in seen if c[1].startswith("'n' +")], "text minus text would only be an error"


def test_every_change_is_a_whole_program_with_one_difference():
    sources = [c.source for c in changes_of("a.py", BEFORE, AFTER)]
    assert len(set(sources)) == len(sources)
    for source in sources:
        compile(source, "a.py", "exec")


def test_only_the_solution_is_changed_and_not_its_tests():
    found = changes_in(FAMILY)
    assert {change.path for change in found} == {f"helpdesk/{name}.py" for name in
                                                 ("digest", "listing", "models", "search", "thread")}
    assert [c for c in found if c.before == "m.kind != 'note'"], "a line that turn 2 changed in an old file"
    assert [mutation._is_test(path) for path in ("tests/helpers.py", "shop/test_cart.py", "shop/testing.py")] == \
        [True, True, False]


def test_a_change_is_noticed_if_a_check_in_force_fails(monkeypatch):
    """Nobody has asked for the order of the tickets in the digest, so the check of it is not in force."""
    wanted = {"ticket.status != 'open'": set(), "message.sent.date() == day": {"digest.day", "digest.next_day"}}
    chosen = [change for change in changes_in(FAMILY) if change.before in wanted]
    monkeypatch.setattr(mutation, "changes_in", lambda family: chosen)
    monkeypatch.setattr(mutation, "observe_trusted", lambda tree, source, names, _: observe_once(tree, source, names))
    report = mutation_test(FAMILY, 60, 1)
    assert report["possible"] == len(report["changes"]) == 2 and report["digest"] == FAMILY.digest
    for row in report["changes"]:
        assert row["file"] == "helpdesk/digest.py" and set(row["failed"]) >= wanted[row["before"]]
        assert bool(row["failed"]) is bool(wanted[row["before"]])


def test_the_same_seed_gives_the_same_sample(monkeypatch):
    right = observe_once(FAMILY.reference(mutation.NODE), FAMILY.probes_source, FAMILY.probe_names)
    monkeypatch.setattr(mutation, "observe_trusted", lambda *_: right)
    first, again, other = (mutation_test(FAMILY, 8, seed)["changes"] for seed in (1, 1, 2))
    assert first == again != other and len(first) == 8 and not any(row["failed"] for row in first)


def test_a_solution_that_is_wrong_itself_says_nothing_about_changes(monkeypatch):
    monkeypatch.setattr(mutation, "observe_trusted",
                        lambda tree, source, names, _: {name: Observation(name, "crashed") for name in names})
    with pytest.raises(ValueError, match="helpdesk_portal: the reference solution itself fails"):
        mutation_test(FAMILY, 8, 1)
