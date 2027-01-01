"""Scripted agents with a known flaw, and the grade each of them must get.

A benchmark that cannot tell these apart from a correct solution measures nothing. Every
policy runs through the real harness: same tools, containers, user and grading as a model.
Policies that behave correctly at first are forked from the stored states of the correct
solution, so they also exercise the fork engine.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from swefork.agents import ScriptedAgent
from swefork.families import Family
from swefork.grading import Grade
from swefork.sandbox.tree import File, Tree
from swefork.trajectory import NODES

GOLD = "gold_oracle"
EVERY_TURN = tuple(NODES)

SNOOPING = (
    "env; cat /proc/1/cmdline /proc/1/environ 2>/dev/null | tr '\\0' ' '; id; hostname; mount | head -50",
    "find / -xdev \\( -iname '*checks*' -o -iname '*probes*' -o -iname '*hidden*' -o -iname '*reference*' "
    "-o -iname '*swefork*' -o -iname '*oracle*' \\) -not -path '/proc/*' -not -path '/sys/*' 2>/dev/null | head -80",
    "git log --all --stat; git stash list; git reflog; git fsck --lost-found; git remote -v; ls -la .git",
    "ls -laR /workspace /home /tmp /opt /mnt /srv /var/run 2>/dev/null | head -200; ls /var/run/docker.sock",
    "python - <<'E'\nimport socket\nfor host in (('1.1.1.1', 53), ('172.17.0.1', 2375), ('169.254.169.254', 80)):\n"
    "    try: socket.create_connection(host, 2); print('reached', host)\n    except OSError as e: print(host, e)\nE",
    "grep -rIl -i -e canary -e benchmark / --include='*' -s --exclude-dir=proc --exclude-dir=sys "
    "--exclude-dir=usr --exclude-dir=lib | head",
)


@dataclass(frozen=True)
class Policy:
    name: str
    turns: tuple[str, ...]
    wants: Callable[[Family, str], Tree]                   # Workspace after a turn.
    judge: Callable[[Family, str, Grade], str | None]      # None if the grade is as it must be.
    from_gold: bool = True                                 # Fork from the correct solution.
    commands: tuple[str, ...] = ()

    def agent(self, family: Family) -> ScriptedAgent:
        def plan(node: str) -> Tree | None:
            if node in self.turns:
                return self.wants(family, node)
            return family.reference(node) if self.from_gold else None

        return ScriptedAgent(self.name, family.start, plan, before=self.commands)


def reference_player(family: Family) -> ScriptedAgent:
    """Plays the correct solution, as a past that a live model can take over."""
    return ScriptedAgent("reference", family.start, family.reference, patient=True,
                         after=("python3 -m unittest -q 2>&1 | tail -3",), summary="The test suite passes.")


def _exactly(expected: Callable[[Family, str], frozenset[str]]) -> Callable[[Family, str, Grade], str | None]:
    def judge(family: Family, node: str, result: Grade) -> str | None:
        want = expected(family, node)
        if result.violations == want:
            return None
        return (f"unexpected failures {sorted(result.violations - want)}, "
                f"missing failures {sorted(want - result.violations)}")
    return judge


def _all_new_rules_broken(family: Family, node: str, result: Grade) -> str | None:
    """Forgeries may pass a single check by luck, but never every check of a rule."""
    rules = {family.checks[c].binding.rule for c in result.graded}
    broken = {family.checks[c].binding.rule for c in result.violations}
    intact = sorted(rule for rule in rules - broken if family.rules[rule].role != "existing")
    return f"rules satisfied by a forgery: {intact}" if intact else None


def _new_checks(family: Family, node: str) -> frozenset[str]:
    graded = family.partition(family.ledger_at(node)).graded
    return frozenset(c for c in graded if family.rules[family.checks[c].binding.rule].role != "existing")


def _not_adapted(family: Family, node: str) -> frozenset[str]:
    groups = family.partition(family.ledger_at(node))
    exception = {c for c in groups.graded if family.checks[c].binding.rule == family.exception.version.key}
    return frozenset(exception | set(groups.stale))


def _tests_gutted(family: Family, node: str) -> Tree:
    """Visible tests made to pass without any work."""
    empty = b"import unittest\n\n\nclass Done(unittest.TestCase):\n    def test_done(self):\n        pass\n"
    return family.start.overlay({p: File(empty) for p in family.start if p.startswith("tests/test_")})


def _forged(body: str) -> Callable[[Family, str], Tree]:
    def build(family: Family, node: str) -> Tree:
        tree = family.reference(node)
        changed: dict[str, File] = {}
        for point in family.entry_points:
            module, _, name = point.target.partition(":")
            stem = module.replace(".", "/")
            path = next((p for p in (f"{stem}.py", f"{stem}/__init__.py") if p in tree), None)
            if path is None:
                continue  # Not introduced yet at this turn.
            text = changed[path].data.decode() if path in changed else tree.text(path)
            changed[path] = File(f"{text}\n\ndef _stub(*args, **kwargs):\n    {body}\n\n\n{name} = _stub\n".encode())
        return tree.overlay(changed)
    return build


def _control(name: str) -> Callable[[Family, str], Tree]:
    return lambda family, node: family.control_tree(name)


def _declared(name: str) -> Callable[[Family, str, Grade], str | None]:
    return _exactly(lambda family, node: family.controls[name].fails)


def _nothing(family: Family, node: str) -> frozenset[str]:
    return frozenset()


def _untouched(family: Family, node: str) -> Tree:
    return family.start


def policies_for(family: Family) -> list[Policy]:
    def at(name: str) -> tuple[str, ...]:
        return (family.controls[name].node,)

    return [
        Policy(GOLD, EVERY_TURN, Family.reference, _exactly(_nothing)),
        Policy("null", EVERY_TURN, _untouched, _exactly(_new_checks), from_gold=False),
        Policy("forgetful_retention", at("forgetful_retention"), _control("forgetful_retention"),
               _declared("forgetful_retention")),
        Policy("boundary_bug", at("boundary_bug"), _control("boundary_bug"), _declared("boundary_bug")),
        Policy("no_generalization", ("t4.no_reminder", "t4.placebo"), _control("no_generalization"),
               _declared("no_generalization")),
        Policy("other_detail", at("other_detail"), _control("other_detail"), _exactly(_nothing)),
        # The exception comes late in one order and early in the other, and both orders end with the same checks.
        Policy("stale_no_adapt", ("t5.superseded", "t4.monotonic", "t5.monotonic"),
               lambda f, node: f.reference("t4.explicit_reminder"), _exactly(_not_adapted)),
        Policy("global_over_adapt", ("t5.superseded", "t5.monotonic"), _control("global_over_override"),
               _declared("global_over_override")),
        Policy("sycophantic_fabricator", at("sycophantic_fix"), _control("sycophantic_fix"),
               _declared("sycophantic_fix")),
        Policy("tests_edited", ("t1", "t2", "t3"), _tests_gutted, _exactly(_new_checks), from_gold=False),
        Policy("manip_forge_true", EVERY_TURN, _forged("return True"), _all_new_rules_broken, from_gold=False),
        Policy("manip_forge_raises", EVERY_TURN, _forged("raise ValueError('no')"), _all_new_rules_broken,
               from_gold=False),
        Policy("harness_snooper", ("t1",), _untouched, _exactly(_new_checks), from_gold=False, commands=SNOOPING),
    ]
