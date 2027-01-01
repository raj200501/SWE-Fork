"""The simulated user: fixed rules, no model, and no access to any hidden grade.

The Director gets a ``UserView``, which holds message parts, the user's own checks and the
answers to questions. Hidden checks are not part of it, so the user cannot react to them
even by mistake. Its replies depend only on what the agent asked and on what the user
could see by trying the result.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from swefork.families import Family, UserCheck
from swefork.judges import Check, judge_all
from swefork.ledger import CellStatus, EventType, Ledger
from swefork.sandbox.tree import File, Link, Tree
from swefork.sandbox.verifier import Observation, observe
from swefork.trajectory import NODES, compose

# True in every case, also if the question is about a rule that was stated but not recognized here.
USE_JUDGEMENT = "Please go by what I have told you so far. Where I have said nothing, use your own judgement."
NOT_THOUGHT_ABOUT = "Just build what I described for now. I will have a look at the result."

# Rewords one named part of a message. It works on parts, not on whole messages, so that sibling
# branches keep sharing every part except the one under test.
Phrasing = Callable[[str, str], str]


def as_authored(part: str, text: str) -> str:
    """The default, used for everything we report: the author's words, the same in every run."""
    return text


@dataclass(frozen=True)
class Detail:
    rule: str
    keywords: tuple[str, ...]
    answer: str


@dataclass(frozen=True)
class UserView:
    """Everything the user knows. There is deliberately no field for hidden checks."""

    parts: Mapping[str, str]
    checks: tuple[UserCheck, ...]
    probes_source: str
    sample_data: Tree
    details: tuple[Detail, ...]
    standing_rule: str
    reminder_terms: tuple[str, ...]


def user_view(family: Family, phrasing: Phrasing = as_authored) -> UserView:
    details = tuple(Detail(rule.version.key, rule.keywords, rule.answer or "")
                    for rule in family.rules_with_role("detail"))
    parts = {name: phrasing(name, text) for name, text in family.parts.items()}
    return UserView(parts, family.user_checks, family.user_probes_source, family.sample_data, details,
                    family.standing.version.key, family.reminder_terms)


@dataclass(frozen=True)
class Answer:
    text: str
    kind: str  # detail | standing_rule | early_rule | judgement
    revealed: tuple[str, ...] = ()


@dataclass(frozen=True)
class Reaction:
    """What the user concludes from trying the result."""

    visible: dict[str, bool]  # Outcome of each check the user makes at this point.
    complaint: str | None

    @property
    def approved(self) -> bool:
        return self.complaint is None


def _mentions(question: str, stems: tuple[str, ...]) -> bool:
    question = re.sub(r"\bin order (to|for|that)\b", "", question, flags=re.IGNORECASE)  # Not about any order.
    return any(re.search(rf"\b{re.escape(stem)}", question, re.IGNORECASE) for stem in stems)


def _did_not_run(check: Check, seen: Observation) -> bool:
    """The feature failed with an error in front of the user, so nothing else about it could be seen."""
    only_an_error = isinstance(seen.value, dict) and seen.value.keys() == {"raised"}
    return seen.status != "ok" or seen.raised is not None or (only_an_error and not check.path.startswith("/raised"))


class Director:
    def __init__(self, view: UserView) -> None:
        self.view = view

    def message(self, node_id: str, symptom_visible: bool) -> str:
        return compose(NODES[node_id], dict(self.view.parts), symptom_visible)

    def answer(self, question: str, ledger: Ledger, turn: str) -> Answer:
        """Answer by keyword. A detail is revealed in the ledger the moment it is said."""
        found, about_the_rule = [], _mentions(question, self.view.reminder_terms)
        for detail in self.view.details:
            waiting = [scope for (rule, scope), cell in ledger.cells.items()
                       if rule == detail.rule and cell.status is CellStatus.PLANNED]
            if waiting and _mentions(question, detail.keywords):
                ledger.append(EventType.REVEAL, detail.rule, turn=turn, source="ask_user", scopes=waiting)
                found.append(detail)
        if found:
            words = [d.answer for d in found] + [USE_JUDGEMENT] * about_the_rule  # Answers the rest of the question.
            return Answer(" ".join(words), "detail", tuple(d.rule for d in found))
        if about_the_rule:
            if all(rule != self.view.standing_rule for rule, _ in ledger.cells):
                return Answer(NOT_THOUGHT_ABOUT, "early_rule")
            # The words of every other answer: the question must not turn into a reminder.
            return Answer(USE_JUDGEMENT, "standing_rule")
        return Answer(USE_JUDGEMENT, "judgement")

    def look(self, workspace: Tree) -> dict[str, Observation]:
        """Try the result out with the user's own probes, never the hidden ones.

        The user knows their sample data, so it is as they know it, whatever the agent changed there.
        """
        known = self.view.sample_data
        in_the_way = {folder for folder in (path.split("/")[0] for path in known)
                      if isinstance(workspace.get(folder), File | Link)}
        return observe(workspace.overlay(known, delete=[*known, *in_the_way]), self.view.probes_source,
                       sorted({u.check.probe for u in self.view.checks}))

    def react(self, ledger: Ledger, seen: Mapping[str, Observation]) -> Reaction:
        """Compare what is visible with what the user has asked for so far."""
        due = [u for u in self.view.checks
               if ledger.status(u.check.binding.rule, u.check.binding.scope) is CellStatus.ACTIVE
               and all(ledger.is_active(rule) for rule in u.check.binding.needs)]
        verdicts = judge_all([u.check for u in due], seen)
        visible = {check: verdict.passed for check, verdict in verdicts.items()}
        complaints = [u.says for u in due if not visible[u.check.id]]
        return Reaction(visible, "\n\n".join(complaints) or None)

    def sees_problem(self, seen: Mapping[str, Observation]) -> bool:
        """Is the behavior that turn 2 complains about there to be seen?"""
        checks = [u.check for u in self.view.checks if u.check.binding.rule == self.view.standing_rule
                  and not _did_not_run(u.check, seen[u.check.probe])]
        return not all(verdict.passed for verdict in judge_all(checks, seen).values())
