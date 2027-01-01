"""A conversation reduced to what its human said. Both corpora are read into this form."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass, replace
from functools import cached_property

from swefork.traces.clean import is_english
from swefork.traces.detect import labels_of

STORED_CHARS, STORED_START, STORED_USES = 200, 80, 5


@dataclass(frozen=True)
class Turn:
    """Everything the person said at one point to start or steer the agent."""

    session: str  # Public id of the session in the corpus.
    raw: str      # As sent. Never written into a result.
    words: str    # The person's own sentences. Empty for a button, a stored prompt or pasted text alone.

    @cached_property
    def labels(self) -> frozenset[str]:
        return labels_of(self.words)


@dataclass(frozen=True)
class Talk:
    turns: tuple[Turn, ...]
    complete: bool = True  # The words behind every request of the person were found.

    @cached_property
    def followups(self) -> tuple[Turn, ...]:
        """Later turns with own words. Labels are judged here only: a first request corrects nothing."""
        return tuple(turn for turn in self.turns[1:] if turn.words)

    @cached_property
    def english(self) -> bool:
        """Are most follow-ups in English? Judged one by one, because one pasted log can outweigh all other words."""
        return 2 * sum(is_english(turn.words) for turn in self.followups) > len(self.followups)

    def has(self, label: str) -> bool:
        return any(label in turn.labels for turn in self.followups)

    def after_rule(self, *labels: str) -> bool:
        """Does one of the labels occur in a later turn than the first standing rule?"""
        rules = [place for place, turn in enumerate(self.followups) if "standing_rule" in turn.labels]
        return bool(rules) and any(turn.labels & set(labels) for turn in self.followups[rules[0] + 1:])

    @cached_property
    def parts(self) -> int:
        """How many of the four parts of the benchmark's pattern were said in its order, counted from the first.

        A correction, a standing rule in the same or a later message, new work in a later one, and an exception or a
        revision in a still later one. Taking the earliest place of each part leaves the most room for the next.
        """
        found = 0
        for turn in self.followups:
            if found == 0 and "correction" in turn.labels:
                found = 1
            if found == 1 and "standing_rule" in turn.labels:
                found = 2
            elif found == 2 and "new_work" in turn.labels:
                found = 3
            elif found == 3 and turn.labels & {"scoped_exception", "revision"}:
                found = 4
        return found


def blank_stored_prompts(talks: Mapping[Hashable, Talk], owner: Mapping[Hashable, str]) -> dict[Hashable, Talk]:
    """Empty the words of long messages that one owner sent in the same form to several conversations.

    Such a message is a saved prompt. Its "always" and "never" were not said about this conversation.
    """
    used: dict[tuple[str, str], set[Hashable]] = defaultdict(set)

    def start(key: Hashable, turn: Turn) -> tuple[str, str] | None:
        return (owner[key], turn.words[:STORED_START]) if len(turn.words) >= STORED_CHARS else None

    for key, talk in talks.items():
        for turn in talk.turns:
            if found := start(key, turn):
                used[found].add(key)
    stored = {found for found, keys in used.items() if len(keys) >= STORED_USES}
    return {key: replace(talk, turns=tuple(replace(turn, words="") if start(key, turn) in stored else turn
                                           for turn in talk.turns)) for key, talk in talks.items()}


def clusters(groups: Iterable[tuple[Hashable, Hashable]]) -> dict[Hashable, int]:
    """Join groups that share a member, for example row groups with tasks of the same repository."""
    parent: dict[Hashable, Hashable] = {}

    def root(x: Hashable) -> Hashable:
        while parent.setdefault(x, x) != x:
            x = parent[x]
        return x

    for group, member in groups:
        parent[root(("member", member))] = root(("group", group))
    numbers: dict[Hashable, int] = {}
    return {name[1]: numbers.setdefault(root(name), len(numbers)) for name in sorted(parent, key=str)
            if name[0] == "group"}
