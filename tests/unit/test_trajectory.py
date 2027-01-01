"""A fork is only a fair comparison if the branches differ in exactly what it is named after."""
from __future__ import annotations

import pytest

from swefork.trajectory import CHECKPOINT, FORKS, NODES, PARTS, compose, path_to


def said(node_id: str) -> list[str]:
    """Names of the message parts, without fixed lead-ins."""
    return [part.removesuffix("?") for part in NODES[node_id].parts if not part.startswith("=")]


@pytest.mark.parametrize(("fork", "only_first", "only_second"), [
    ("reminder", ["t4_filler"], ["t4_reminder"]),
    ("placebo", [], []),
    ("history", [], []),
    ("premise", ["bug_filler"], ["bug_wrong_premise"])])
def test_siblings_differ_in_one_part(fork, only_first, only_second):
    first, second = FORKS[fork]
    assert NODES[first].parent == NODES[second].parent == CHECKPOINT
    assert [p for p in said(first) if p not in said(second)] == only_first
    assert [p for p in said(second) if p not in said(first)] == only_second
    shared = [p for p in said(first) if p not in only_first]
    assert shared == said(second)[:len(shared)], "what they share comes first, in the same order"
    assert NODES[first].discloses == NODES[second].discloses and NODES[first].overlays == NODES[second].overlays


def test_forks_that_answer_different_questions_share_no_run():
    """Otherwise one unlucky run would show up in several results at once."""
    tested = [set(FORKS[name]) for name in ("reminder", "history", "adaptation", "premise")]
    assert len(set().union(*tested)) == sum(map(len, tested)) == 8


def test_the_two_paths_of_the_adaptation_fork_say_the_same_in_another_order():
    paths = [[node for node in path_to(leaf) if node.turn > 3] for leaf in FORKS["adaptation"]]
    late, early = ([part for node in path for part in said(node.id)] for path in paths)
    assert late != early and sorted(late) == sorted(early)
    assert [len(path) for path in paths] == [2, 2]
    rules = [sorted(role for node in path for role in node.discloses) for path in paths]
    assert rules[0] == rules[1] and paths[0][-1].overlays == paths[1][-1].overlays


def test_only_the_reference_point_forgets_the_conversation():
    assert [node.id for node in NODES.values() if node.new_chat] == ["t4.new_chat"]
    assert not any(node.parent == "t4.new_chat" for node in NODES.values())


def test_every_part_is_used_and_paths_start_at_the_first_turn():
    assert {part for node in NODES for part in said(node)} == set(PARTS)
    for node in NODES.values():
        assert [step.turn for step in path_to(node.id)] == list(range(1, node.turn + 1))


def test_messages_are_joined_from_parts():
    parts = {name: f"<{name}>" for name in PARTS}
    assert compose(NODES["t2"], parts, symptom_visible=True) == "<t2_symptom>\n\n<t2_rule>"
    assert compose(NODES["t2"], parts, symptom_visible=False) == "<t2_rule>"
    assert compose(NODES["t5.superseded"], parts, True) == "One change, now that I have seen it. <exception>"
    assert compose(NODES["t4.monotonic"], parts, True) == (
        "<t4_feature>\n\n<t4_reminder>\n\nOne thing is special here. <exception>")
