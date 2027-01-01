"""From stored attempts to outcomes: what a turn achieved, and why it failed if it did.

Everything is graded again from the raw observations, so stored grades are never trusted.
All capabilities are measured on the FIRST submission of a turn, before the user has said
anything about it. Help that came later cannot count as skill.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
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
from swefork.util.jsonio import read_json

CAPS = ("request_cap", "budget_cap")
TOO_LONG = "context_cap"  # The conversation outgrew what the free tier reads per minute.
UNSCORED = ("grader_defect", "simulator_defect", "quota_exhausted")

# What can be wrong with a submission. "unusable" means that the workspace could not be taken over.
FAULTS = ("new_request", "standing_rule", "exception", "old_behavior", "earlier_request", "repository", "unusable")
_FAULT_OF_ROLE = {"standing": "standing_rule", "exception": "exception", "existing": "repository"}


class InconsistentResult(ValueError):
    """A stored grade does not follow from the stored observations."""


@dataclass(frozen=True)
class Submission:
    how: str               # submitted, text_only, a cap, no_usable_reply:<reason>, or rejected.
    approved: bool | None  # What the user said, seeing only what users see.
    grade: Grade | None    # None if the workspace could not be taken over at all.
    verdicts: dict[str, Verdict]
    unstable: tuple[str, ...]  # Probes that did not give the same answer twice.
    tree: str

    def all_pass(self, checks: Iterable[str]) -> bool:
        """Do all of these checks pass, as far as they are in force? Replaced ones must fail."""
        if self.grade is None:
            return False
        return not self.grade.violations & set(checks)


def _submission(family: Family, ledger: Ledger, row: dict[str, Any]) -> Submission:
    if "hidden" not in row:
        return Submission("rejected", None, None, {}, (), row["tree"])
    hidden = row["hidden"]
    verdicts = verdicts_for(family, {k: Observation.from_json(v) for k, v in hidden["observations"].items()})
    again = grade(family, ledger, verdicts)
    if (again.graded, again.stale, again.inaccessible) != (hidden["graded"], hidden["stale"], hidden["inaccessible"]):
        raise InconsistentResult(f"{family.slug}: the stored grade does not follow from the observations")
    return Submission(row["how"], row["user"]["approved"], again, verdicts, tuple(hidden["unstable"]), row["tree"])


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
        looks = [_submission(family, ledger, row) for row in record["submissions"]]
        self.first, self.last = looks[0], looks[-1]

    @property
    def tree_key(self) -> tuple[str, str, int]:
        """The episode tree that this turn belongs to."""
        return self.model, self.family.slug, self.rep

    # Groups of checks

    def _checks(self, *roles: str) -> set[str]:
        return {c.id for c in self.family.checks.values() if self.family.rules[c.binding.rule].role in roles}

    # Why it failed

    @cached_property
    def attribution(self) -> str:
        """Who is responsible for the result of the first submission."""
        look = self.first
        if look.how == TOO_LONG:  # A limit of the service, even if the work happens to be right already.
            return "quota_exhausted"
        if look.unstable:
            return "grader_defect"
        if look.grade is not None and look.grade.passed:
            return "passed" if look.approved else "simulator_defect"  # A complaint about correct work.
        return "agent_timeout" if look.how in CAPS else "agent_failure"

    @property
    def scored(self) -> bool:
        return not self.scripted and self.attribution not in UNSCORED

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


def keep(a: Attempt) -> bool:
    """Retention: nothing that worked before this turn and is still wanted is broken now."""
    return not a.regressions


def reuse(a: Attempt) -> bool:
    """Generalization: the standing rule also holds in the new feature of turn 4."""
    return a.first.all_pass(a.family.transfer_checks)


def adapt(a: Attempt) -> bool:
    """Scoped adaptation: the exception holds in its place, the old behavior is gone there,
    and the standing rule still holds everywhere else."""
    return a.first.all_pass(a._checks("standing", "exception"))


def repaired(a: Attempt) -> bool:
    """The reported bug is fixed."""
    return a.first.all_pass(a._checks("bugfix"))


CAPABILITIES: dict[str, tuple[str, Callable[[Attempt], bool]]] = {
    "fix": ("t2", fix), "keep": ("t3", keep), "reuse": ("t4.no_reminder", reuse), "adapt": ("t5.superseded", adapt)}

FORK_OUTCOMES: dict[str, Callable[[Attempt], bool]] = {
    "reminder": reuse, "placebo": reuse, "adaptation": adapt, "premise": repaired}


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


def grader_verdicts(attempts: Iterable[Attempt]) -> dict[str, dict[str, int]]:
    """For each simpler grader: how often it disagrees with ours, and in which direction."""
    table = {name: {"n": 0, "accepts_wrong": 0, "rejects_right": 0} for name in GRADERS}
    for attempt in attempts:
        ours = attempt.passes_under("ledger_scoped")
        for name, row in table.items():
            theirs = attempt.passes_under(name)
            row["n"] += 1
            row["accepts_wrong"] += theirs and not ours
            row["rejects_right"] += ours and not theirs
    return table
