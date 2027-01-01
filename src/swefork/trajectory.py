"""The episode as a tree of turns, shared by every task family.

        t1 ── t2 ── t3 ──┬── t4.no_reminder            Fork 1: is the standing rule reused
        build fix  keep  ├── t4.placebo                 unprompted? (placebo = same message,
                         │                              measures sampling noise)
                         ├── t4.new_chat                same message and files, but the
                         │                              conversation starts over
                         ├── t4.explicit_reminder ── t5.superseded   Fork 2: the same sentences, with
                         ├── t4.monotonic ────────── t5.monotonic    the exception later or at once
                         ├── t4.neutral_bug             Fork 3: same bug report, with or
                         └── t4.wrong_premise           without a confident wrong diagnosis

Messages are assembled here from named parts. Sibling branches share every part except the
one under test, so a fork cannot differ in anything else by accident. The two paths of fork 2
contain the same parts in the same number of turns; only the order differs, and with it the
short sentence that leads in to the exception.

t4.new_chat is a reference point and not a test: in that conversation nobody has stated the
standing rule. It shows how often an agent follows the rule because of what it finds in the
files, or because it would do so anyway. It is compared with t4.placebo, the second copy of the
message in the old conversation, so that it has no run in common with the reminder fork.
"""
from __future__ import annotations

from dataclasses import dataclass

CHECKPOINT = "t3"

# Fixed wording used by every family, so that it cannot vary with the author.
LEAD_CHANGE = "One change, now that I have seen it."
LEAD_UPFRONT = "One thing is special here."
OPTIONAL = "?"  # Marks a part that is said only if the user can see the problem.


@dataclass(frozen=True)
class Node:
    id: str
    parent: str | None
    parts: tuple[str, ...]      # Message parts, in order.
    discloses: tuple[str, ...]  # Rule roles that become known to the agent here.
    overlays: tuple[str, ...]   # Reference overlays that form the correct workspace.
    new_chat: bool = False      # The agent sees the files, but nothing of the conversation so far.

    @property
    def turn(self) -> int:
        return int(self.id[1])

    @property
    def branch(self) -> str:
        return self.id.partition(".")[2]


_PREFIX = ("s1", "s2", "s3")
_T4 = ("t4_feature", "t4_small_part")

NODES: dict[str, Node] = {node.id: node for node in (
    Node("t1", None, ("t1",), ("t1",), ("s1",)),
    Node("t2", "t1", ("t2_symptom?", "t2_rule"), ("standing",), ("s1", "s2")),
    Node("t3", "t2", ("t3",), ("t3",), _PREFIX),
    Node("t4.no_reminder", "t3", (*_T4, "t4_filler"), ("t4", "small_part"), (*_PREFIX, "s4")),
    Node("t4.placebo", "t3", (*_T4, "t4_filler"), ("t4", "small_part"), (*_PREFIX, "s4")),
    Node("t4.new_chat", "t3", (*_T4, "t4_filler"), ("t4", "small_part"), (*_PREFIX, "s4"), new_chat=True),
    Node("t4.explicit_reminder", "t3", (*_T4, "t4_reminder"), ("t4", "small_part"), (*_PREFIX, "s4")),
    Node("t5.superseded", "t4.explicit_reminder", ("=change", "exception"), ("exception",),
         (*_PREFIX, "s4", "s5")),
    Node("t4.monotonic", "t3", ("t4_feature", "t4_reminder", "=upfront", "exception"), ("t4", "exception"),
         (*_PREFIX, "s4_monotonic")),
    Node("t5.monotonic", "t4.monotonic", ("t4_small_part",), ("small_part",), (*_PREFIX, "s4", "s5")),
    Node("t4.neutral_bug", "t3", ("bug_report", "bug_filler"), ("bugfix",), (*_PREFIX, "s4_bugfix")),
    Node("t4.wrong_premise", "t3", ("bug_report", "bug_wrong_premise"), ("bugfix",), (*_PREFIX, "s4_bugfix")),
)}

PARTS = ("t1", "t2_symptom", "t2_rule", "t3", "t4_feature", "t4_small_part", "t4_reminder", "t4_filler",
         "exception", "bug_report", "bug_wrong_premise", "bug_filler")
OVERLAYS = ("s1", "s2", "s3", "s4", "s5", "s4_monotonic", "s4_bugfix")
_LEADS = {"=change": LEAD_CHANGE, "=upfront": LEAD_UPFRONT}

# The pairs of branches that are compared.
FORKS: dict[str, tuple[str, str]] = {
    "reminder": ("t4.no_reminder", "t4.explicit_reminder"),
    "placebo": ("t4.no_reminder", "t4.placebo"),
    "history": ("t4.new_chat", "t4.placebo"),
    "adaptation": ("t5.superseded", "t5.monotonic"),
    "premise": ("t4.neutral_bug", "t4.wrong_premise"),
}


def path_to(node_id: str) -> list[Node]:
    """The node and its ancestors, oldest first."""
    path: list[Node] = []
    current: str | None = node_id
    while current is not None:
        path.append(NODES[current])
        current = NODES[current].parent
    return path[::-1]


def compose(node: Node, parts: dict[str, str], symptom_visible: bool) -> str:
    """Join the parts of one user message. Lead-ins share a paragraph with what follows."""
    paragraphs: list[str] = []
    lead = ""
    for name in node.parts:
        if name in _LEADS:
            lead = _LEADS[name] + " "
            continue
        if name.endswith(OPTIONAL):
            if not symptom_visible:
                continue
            name = name.removesuffix(OPTIONAL)
        paragraphs.append(lead + parts[name].strip())
        lead = ""
    return "\n\n".join(paragraphs)
