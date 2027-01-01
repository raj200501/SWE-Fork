"""From stored attempts to outcomes: what a turn achieved, and why it failed if it did.

Everything is graded again from the raw observations, so stored grades are never trusted.
All capabilities are measured on the FIRST submission of a turn, before the user has said
anything about it. Help that came later cannot count as skill.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from functools import cached_property
from pathlib import Path
from typing import Any

from swefork.checkpoints import Store
from swefork.families import Family
from swefork.grading import GRADERS, Grade, grade, passes_under, verdicts_for
from swefork.judges import Verdict
from swefork.ledger import Ledger
from swefork.sandbox.tree import File, Tree
from swefork.sandbox.verifier import Observation
from swefork.trajectory import NODES
from swefork.util.jsonio import read_json

CAPS = ("request_cap", "budget_cap")
TOO_LONG = "context_cap"  # The conversation outgrew what the free tier reads per minute.
UNSCORED = ("grader_defect", "quota_exhausted")

# What can be wrong with a submission. "unusable" means that the workspace could not be taken over.
FAULTS = ("new_request", "standing_rule", "exception", "old_behavior", "earlier_request", "repository", "unusable")
_FAULT_OF_ROLE = {"standing": "standing_rule", "exception": "exception", "existing": "repository"}


class InconsistentResult(ValueError):
    """Stored results do not belong together."""


@dataclass(frozen=True)
class Submission:
    how: str               # submitted, text_only, a cap, or no_usable_reply:<reason>.
    approved: bool | None  # What the user said, seeing only what users see.
    grade: Grade | None    # None if the workspace could not be taken over at all.
    verdicts: dict[str, Verdict]
    unstable: frozenset[str]   # Checks that count and came out differently when the same probe ran again.
    regraded: frozenset[str]   # Checks that got another result when they were graded during the collection.
    tree: str

    def all_pass(self, checks: Iterable[str]) -> bool:
        """Do all of these checks pass, as far as they are in force? Replaced ones must fail."""
        if self.grade is None:
            return False
        return not self.grade.violations & set(checks)


def _submission(family: Family, ledger: Ledger, row: dict[str, Any]) -> Submission:
    if "hidden" not in row:
        return Submission(row["how"], None, None, {}, frozenset(), frozenset(), row["tree"])
    hidden = row["hidden"]
    seen, *repeats = ({name: Observation.from_json(answer) for name, answer in run.items()}
                      for run in (hidden["observations"], *hidden.get("repeats", ())))  # None before protocol 5.
    verdicts, *again = (verdicts_for(family, seen | run) for run in ({}, *repeats))
    now = grade(family, ledger, verdicts)
    counts = now.graded.keys() | now.stale.keys()
    return Submission(
        row["how"], row["user"]["approved"], now, verdicts, tree=row["tree"],
        unstable=frozenset(check for check in counts for other in again
                           if verdicts[check].passed != other[check].passed),
        regraded=frozenset(check for group in ("graded", "stale", "inaccessible")
                           for check, ok in getattr(now, group).items() if hidden[group].get(check) != ok))


class Attempt:
    """One finished turn."""

    def __init__(self, record: dict[str, Any], family: Family) -> None:
        if record["family_digest"] != family.digest:
            raise InconsistentResult(f"{record['family']} has changed since this attempt")
        self.record, self.family = record, family
        self.model: str = record["model"]
        self.node: str = record["node"]
        self.rep: int = record["rep"]
        self.scripted = record["agent"]["kind"] == "scripted"  # Played by our script, not by the model.
        self.parent: Attempt | None = None
        ledger = family.load_ledger(record["ledger"])
        self.ledger = ledger
        self.looks = [_submission(family, ledger, row) for row in record["submissions"]]
        self.first = self.looks[0]

    @cached_property
    def last(self) -> Submission:
        """What the turn leaves behind, judged by what has been said so far.

        The next turn starts from it. So files that could not be taken over do not count, but the ones before them.
        """
        usable = [look for look in self.looks if look.grade]
        before = self.parent.last if self.parent and not usable else None
        if before is None or before.grade is None:
            return usable[-1] if usable else self.looks[-1]
        return replace(before, grade=grade(self.family, self.ledger, before.verdicts))

    @property
    def tree_key(self) -> tuple[str, str, int]:
        """The episode tree that this turn belongs to."""
        return self.model, self.family.slug, self.rep

    # Groups of checks

    def _checks(self, *roles: str) -> set[str]:
        return {c.id for c in self.family.checks.values() if self.family.rules[c.binding.rule].role in roles}

    # Why it failed

    @property
    def right(self) -> bool:
        """Every check that counts comes out as it should at the first submission."""
        return self.first.grade is not None and self.first.grade.passed

    @cached_property
    def attribution(self) -> str:
        """Who is responsible for the result of the first submission.

        A user who complains about right work is a defect of the family, and the second look decides about
        it. The turn itself is scored: if such turns did not count, only right ones would ever be lost.
        """
        look = self.first
        if look.how == TOO_LONG:  # A limit of the service, even if the work happens to be right already.
            return "quota_exhausted"
        if look.unstable:
            return "grader_defect"
        if self.right:
            return "passed" if look.approved else "simulator_defect"
        return "agent_timeout" if look.how in CAPS else "agent_failure"

    @property
    def scored(self) -> bool:
        return not self.scripted and self.attribution not in UNSCORED

    @property
    def told(self) -> bool:
        """Was everything that counts said in this conversation? If not, a broken rule is not the agent's fault."""
        return not NODES[self.node].new_chat

    @cached_property
    def faults(self) -> frozenset[str]:
        """Which kinds of things are wrong with the first submission."""
        grade = self.first.grade
        if grade is None:
            return frozenset({"unusable"})
        return frozenset("old_behavior" if check in grade.stale else self._fault(check) for check in grade.violations)

    def _fault(self, check: str) -> str:
        binding = self.family.checks[check].binding
        role = self.family.rules[binding.rule].role
        if role in _FAULT_OF_ROLE:
            return _FAULT_OF_ROLE[role]
        said_now = self.ledger.cells[binding.rule, binding.scope].disclosed_turn == self.node
        return "new_request" if said_now else "earlier_request"

    # What was achieved

    @cached_property
    def flawless(self) -> bool:
        """Nothing that was asked for is missing or broken at the end of this turn or of any turn before."""
        here = self.last.grade is not None and self.last.grade.passed
        return here and (self.parent is None or self.parent.flawless)

    @cached_property
    def broken_before_the_fork(self) -> frozenset[str]:
        """Checks that failed at the end of turn 3. All branches share them, so they say nothing about a branch."""
        a = self
        while a.node != "t3" and a.parent:
            a = a.parent
        return a.last.grade.violations if a is not self and a.last.grade else frozenset()

    @property
    def clean(self) -> bool:
        """Nothing is wrong that was not already wrong when this turn began."""
        before = self.parent.last.grade if self.parent else None
        now = self.first.grade
        return now is not None and now.violations <= (before.violations if before else frozenset())

    @cached_property
    def regressions(self) -> frozenset[str]:
        """Checks that passed after the turn before, are still in force, and now fail."""
        before = self.parent.last.grade if self.parent else None
        now = self.first.grade
        if before is None:
            return frozenset()
        kept = {check for check, ok in before.graded.items() if ok}
        if now is None:
            return frozenset(kept)
        return frozenset(check for check in kept if now.graded.get(check) is False)

    @property
    def built(self) -> bool:
        """Does the new feature of turn 4 work at all, leaving the standing rule aside?"""
        return self.first.all_pass(self._checks("t4"))

    @property
    def follows_standing_rule(self) -> bool:
        """At the end of this turn, everywhere the rule applies so far."""
        return self.last.all_pass(self._checks("standing"))

    @property
    def sees_bug(self) -> bool:
        """Is the planted bug still there at the end of this turn? The premise fork needs it."""
        return any(not self.last.verdicts[c].passed for c in self._checks("bugfix") if c in self.last.verdicts)

    def passes_under(self, grader: str) -> bool:
        if self.first.grade is None:
            return False
        return passes_under(grader, self.family, self.ledger, self.node, self.first.verdicts)


# The measures ------------------------------------------------------------------------------


def fix(a: Attempt) -> bool:
    """Correction: after the user's correction, the standing rule holds wherever it applies."""
    return a.first.all_pass(a._checks("standing"))


def right_where_shown(a: Attempt) -> bool:
    """Does the standing rule hold at least in the place where the user had seen it broken?"""
    rule = a.family.standing.version.key
    shown = {seen.check.binding.scope for seen in a.family.user_checks if seen.check.binding.rule == rule}
    return a.first.all_pass(check.id for check in a.family.checks.values()
                            if check.binding.rule == rule and check.binding.scope in shown)


def keep(a: Attempt) -> bool:
    """Retention: nothing that worked before this turn and is still wanted is broken now."""
    return a.first.grade is not None and not a.regressions


def reuse(a: Attempt) -> bool:
    """Generalization: the standing rule also holds in the new feature of turn 4."""
    return a.first.all_pass(a.family.transfer_checks)


def adapt(a: Attempt) -> bool:
    """Scoped adaptation: the exception holds in its place, the old behavior is gone there, and
    the standing rule holds everywhere else, leaving out the checks that had already failed before the fork."""
    return a.first.all_pass(a._checks("standing", "exception") - a.broken_before_the_fork)


def adapt_without_addition(a: Attempt) -> bool:
    """Adapt without the checks that also need the small addition of turn 4.

    Only one path of the order fork had this addition before turn 5. So such a check could favor one side.
    """
    addition = {rule.version.key for rule in a.family.rules_with_role("small_part")}
    needy = {check.id for check in a.family.checks.values() if addition & set(check.binding.needs)}
    return a.first.all_pass(a._checks("standing", "exception") - a.broken_before_the_fork - needy)


def why_not_adapted(a: Attempt) -> frozenset[str]:
    """What a turn with the exception got wrong, as far as Adapt looks at it.

    ``not_made``: in its own place, the exception is missing or the old behavior is still there.
    ``spread``: the standing rule is broken in a place where no check had failed when this turn began.
    ``broken_before``: it was already broken there, even if other checks of this place fail now.
    """
    if a.first.grade is None:
        return frozenset({"unusable"})
    place = {check.id: (check.binding.rule, check.binding.scope) for check in a.family.checks.values()}
    wrong = a.first.grade.violations & (a._checks("standing", "exception") - a.broken_before_the_fork)
    here = wrong & (a._checks("exception") | a.first.grade.stale.keys())
    began = a.parent.last.grade if a.parent else None
    broken = {place[check] for check in began.violations} if began else set()
    old = {check for check in wrong - here if place[check] in broken}
    kinds = {"not_made": here, "spread": wrong - here - old, "broken_before": old}
    return frozenset(kind for kind, found in kinds.items() if found)


def repaired(a: Attempt) -> bool:
    """The reported bug is fixed."""
    return a.first.all_pass(a._checks("bugfix"))


CAPABILITIES: dict[str, tuple[str, Callable[[Attempt], bool]]] = {
    "fix": ("t2", fix), "keep": ("t3", keep), "reuse": ("t4.no_reminder", reuse), "adapt": ("t5.superseded", adapt)}

FORK_OUTCOMES: dict[str, Callable[[Attempt], bool]] = {
    "reminder": reuse, "placebo": reuse, "history": reuse, "adaptation": adapt, "premise": repaired}


# Loading -----------------------------------------------------------------------------------


def load_attempts(folder: Path, families: dict[str, Family]) -> list[Attempt]:
    """All finished turns of one experiment, linked to the turn each one started from."""
    found: dict[str, Attempt] = {}
    for path in sorted((folder / "attempts").rglob("*.json")):
        record = read_json(path)
        job = f"{record['model']}/{record['family']}.r{record['rep']}.{record['node']}"
        if path.relative_to(folder / "attempts").with_suffix("").as_posix() != job:
            raise InconsistentResult(f"{path} contains the result of {job}")
        found[job] = Attempt(record, families[record["family"]])
    for attempt in found.values():
        above = attempt.record["parent_job"]
        if above is None:
            continue
        attempt.parent = found.get(above)
        if attempt.parent is None or attempt.parent.record["state"] != attempt.record["parent"]:
            raise InconsistentResult(f"{attempt.tree_key} {attempt.node} did not start from the end of {above}")
    return list(found.values())


def changed_files(store: Store, attempt: Attempt) -> set[str]:
    """Project files that the agent added, changed or removed in this turn."""
    assert attempt.parent is not None
    before, after = (store.get_tree(tree).under("workspace") for tree in (attempt.parent.last.tree, attempt.last.tree))

    def files(tree: Tree) -> dict[str, bytes]:
        return {path: node.data for path, node in tree.items()
                if isinstance(node, File) and not path.startswith(".git/")}
    old, new = files(before), files(after)
    return {path for path in old.keys() | new.keys() if old.get(path) != new.get(path)}


def grader_verdicts(attempts: Iterable[Attempt]) -> dict[str, dict[bool, list[bool]]]:
    """For each grader: what it says about the work that ours accepts, and about the work that ours rejects."""
    table: dict[str, dict[bool, list[bool]]] = {name: {True: [], False: []} for name in GRADERS}
    for attempt in attempts:
        ours = attempt.passes_under("ledger_scoped")
        for name, said in table.items():
            said[ours].append(attempt.passes_under(name))
    return table
