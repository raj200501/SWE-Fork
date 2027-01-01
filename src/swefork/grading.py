"""Turn stored observations into grades, under our grader and under simpler ones.

Grading needs only observations, checks and the ledger, so any attempt can be graded again
offline. The alternative graders exist to measure what each of our design choices changes.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from swefork.families import Family
from swefork.judges import Verdict, judge_all
from swefork.ledger import Ledger
from swefork.sandbox.tree import File, Link, Tree
from swefork.sandbox.verifier import Observation, observe
from swefork.trajectory import path_to


@dataclass(frozen=True)
class Grade:
    """``graded`` and ``stale`` map a check to True if the agent did the right thing."""

    graded: dict[str, bool]        # In force: the check must pass.
    stale: dict[str, bool]         # Replaced: the check must fail, so the old behavior is gone.
    inaccessible: dict[str, bool]  # Never said to the agent: reported, never counted.

    @property
    def violations(self) -> frozenset[str]:
        return frozenset(check for group in (self.graded, self.stale) for check, ok in group.items() if not ok)

    @property
    def passed(self) -> bool:
        return not self.violations


def grade(family: Family, ledger: Ledger, verdicts: Mapping[str, Verdict]) -> Grade:
    groups = family.partition(ledger)
    return Grade({check: verdicts[check].passed for check in groups.graded},
                 {check: not verdicts[check].passed for check in groups.stale},
                 {check: verdicts[check].passed for check in groups.inaccessible})


def observe_hidden(family: Family, workspace: Tree) -> dict[str, Observation]:
    return observe(workspace, family.probes_source, family.probe_names)


def observe_user(family: Family, workspace: Tree) -> dict[str, Observation]:
    """The user tries the program with the sample data as they know it, whatever the agent changed there."""
    known = family.sample_data
    in_the_way = {folder for folder in (path.split("/")[0] for path in known)
                  if isinstance(workspace.get(folder), File | Link)}
    return observe(workspace.overlay(known, delete=[*known, *in_the_way]), family.user_probes_source,
                   sorted({u.check.probe for u in family.user_checks}))


def verdicts_for(family: Family, observations: Mapping[str, Observation]) -> dict[str, Verdict]:
    return judge_all(family.checks.values(), observations)


# Alternative graders. Each returns the checks it would require to pass at a node. ------------

def _ledger_scoped(family: Family, ledger: Ledger, node: str) -> set[str]:
    return set(family.partition(ledger).graded)


def _final_only(family: Family, ledger: Ledger, node: str) -> set[str]:
    """Knows only the end state: the rules in force after the last turn, at every checkpoint."""
    return set(family.partition(family.ledger_at("t5.superseded", asked=True)).graded)


def _newest_stage_only(family: Family, ledger: Ledger, node: str) -> set[str]:
    """Checks what the latest message asked for and nothing else."""
    newest = {rule.version.key for role in path_to(node)[-1].discloses for rule in family.rules_with_role(role)}
    return {c for c in family.partition(ledger).graded if family.checks[c].binding.rule in newest}


def _cumulative_nonretiring(family: Family, ledger: Ledger, node: str) -> set[str]:
    """Adds tests turn by turn and never removes one that a later message has replaced."""
    groups = family.partition(ledger)
    return set(groups.graded) | set(groups.stale)


def _ignore_disclosure(family: Family, ledger: Ledger, node: str) -> set[str]:
    """Also requires details that the user never mentioned."""
    groups = family.partition(ledger)
    return set(groups.graded) | set(groups.inaccessible)


GRADERS: dict[str, Callable[[Family, Ledger, str], set[str]]] = {
    "ledger_scoped": _ledger_scoped,
    "final_only": _final_only,
    "newest_stage_only": _newest_stage_only,
    "cumulative_nonretiring": _cumulative_nonretiring,
    "ignore_disclosure": _ignore_disclosure,
}


def passes_under(grader: str, family: Family, ledger: Ledger, node: str, verdicts: Mapping[str, Verdict]) -> bool:
    """Would this grader accept the submission? Only ours also looks at replaced behavior."""
    if grader == "ledger_scoped":
        return grade(family, ledger, verdicts).passed
    return all(verdicts[check].passed for check in GRADERS[grader](family, ledger, node))
