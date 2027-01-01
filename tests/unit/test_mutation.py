"""The small changes of the mutation test. Running them needs Docker; finding them does not."""
from swefork.mutation import added_lines, changes_of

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
