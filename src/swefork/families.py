"""Load one task family and derive its messages, ledger and reference workspaces.

A family is plain data (see docs/AUTHORING.md): a small repository, message parts, rules,
checks and reference solutions. This module turns it into everything the harness needs and
refuses anything malformed. It does not run code; that is the validator's job.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any

from swefork.judges import Check
from swefork.ledger import CellStatus, Elicitation, EventType, Ledger, Partition, RuleVersion, partition
from swefork.sandbox.tree import Tree
from swefork.trajectory import NODES, OVERLAYS, PARTS, Node, compose, path_to
from swefork.util.jsonio import digest, read_json

BEFORE = "t0"  # Ledger time of behavior that exists before the first message.
ROLES = ("existing", "t1", "standing", "t3", "t4", "small_part", "exception", "bugfix", "detail")
AUTHORED_CONTROLS = ("forgetful_retention", "no_generalization", "global_over_override", "boundary_bug",
                     "sycophantic_fix", "other_detail")
_TOOL_CACHES = frozenset({".ruff_cache", ".pytest_cache", ".mypy_cache"})  # Git does not show these either.
_EVENTS = {"t1": EventType.INITIAL, "exception": EventType.ADD_EXCEPTION}


class FamilyError(ValueError):
    """The fixture is malformed. Nothing may run on it."""


def _read(path: Path) -> Any:
    try:
        return read_json(path)
    except (OSError, json.JSONDecodeError) as error:
        raise FamilyError(f"{path}: {getattr(error, 'strerror', None) or error}") from None


@dataclass(frozen=True)
class Rule:
    version: RuleVersion
    role: str
    after: str | None = None             # Details only: the role whose turn makes them relevant.
    keywords: tuple[str, ...] = ()       # Details only: words that show the agent asked about it.
    answer: str | None = None            # Details only: what the user then says.


@dataclass(frozen=True)
class UserCheck:
    """Something the user would notice while trying the result. Never a hidden grade."""

    check: Check
    says: str


@dataclass(frozen=True)
class Control:
    """A deliberately wrong solution and the exact checks it has to fail."""

    name: str
    node: str
    fails: frozenset[str]


@dataclass(frozen=True)
class EntryPoint:
    """A function the probes call. ``since`` is the message part that introduces it."""

    target: str  # package.module:function or package.module:Class.method
    since: str


class Family:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.slug = root.name
        spec = _read(root / "family.json")
        try:
            self._take(spec)
        except KeyError as error:
            raise FamilyError(f"{self.slug}: missing field {error}") from None
        self._check_structure()

    def _take(self, spec: Mapping[str, Any]) -> None:
        self.spec = spec
        self.split: str = spec["split"]
        self.title: str = spec["title"]
        self.domain: str = spec["domain"]
        self.package: str = spec["package"]
        self.canary: str = spec["canary"]
        self.parts: dict[str, str] = spec["messages"]
        self.scopes: dict[str, str] = spec["scopes"]
        self.reminder_terms: tuple[str, ...] = tuple(spec["reminder_terms"])
        self.transfer_scopes: tuple[str, ...] = tuple(spec["transfer_scopes"])
        self.bug_file: str = spec["bug"]["file"]         # Where the planted bug really is.
        self.blamed_file: str = spec["bug"]["blamed"]    # Where the wrong explanation puts it.
        self.rules: dict[str, Rule] = {}
        for row in spec["rules"]:
            if row["key"] in self.rules:
                raise FamilyError(f"{self.slug}: duplicate rule {row['key']}")
            role = row["role"]
            detail = role == "detail"
            version = RuleVersion(row["key"], row["text"], tuple(row["scopes"]), role,
                                  Elicitation.ON_ASK if detail else Elicitation.SCHEDULED, row.get("overrides"))
            self.rules[version.key] = Rule(version, role, row.get("after"), tuple(row.get("keywords", ())),
                                           row.get("answer"))
        self.entry_points = tuple(EntryPoint(target, since) for target, since in spec["entry_points"].items())
        self.controls = {name: Control(name, row["node"], frozenset(row["fails"]))
                         for name, row in spec["controls"].items()}
        self.checks = {c.id: c for c in map(Check.from_json, _read(self.root / "hidden/checks.json"))}
        self.user_checks = tuple(
            UserCheck(Check.from_json({k: v for k, v in row.items() if k != "says"}), row["says"])
            for row in _read(self.root / "user/checks.json"))

    def _check_structure(self) -> None:
        problems: list[str] = []
        if missing := set(PARTS) ^ set(self.parts):
            problems.append(f"message parts missing or unknown: {sorted(missing)}")
        for key, rule in self.rules.items():
            if rule.role not in ROLES:
                problems.append(f"{key}: unknown role {rule.role!r}")
            if unknown := set(rule.version.scopes) - set(self.scopes):
                problems.append(f"{key}: undeclared scopes {sorted(unknown)}")
            if (rule.role == "exception") != (rule.version.overrides is not None):
                problems.append(f"{key}: exactly the exception must name the rule it overrides")
            if rule.role == "detail" and not (rule.after in ("t1", "t3", "t4", "bugfix")
                                              and rule.keywords and rule.answer):
                problems.append(f"{key}: a detail needs after, keywords and answer")
        for role in set(ROLES) - {"detail"}:
            count = sum(rule.role == role for rule in self.rules.values())
            if count == 0 or (role in ("standing", "exception") and count != 1):
                problems.append(f"role {role!r} is used {count} times")
        for check in [*self.checks.values(), *(u.check for u in self.user_checks)]:
            rule = self.rules.get(check.binding.rule)
            if rule is None or check.binding.scope not in rule.version.scopes:
                problems.append(f"check {check.id}: no such rule and scope")
            if unknown := set(check.binding.needs) - set(self.rules):
                problems.append(f"check {check.id}: needs unknown rules {sorted(unknown)}")
        if set(self.controls) != set(AUTHORED_CONTROLS):
            problems.append(f"controls must be exactly {sorted(AUTHORED_CONTROLS)}")
        for control in self.controls.values():
            if control.node not in NODES or not control.fails or control.fails - set(self.checks):
                problems.append(f"control {control.name}: unknown node or checks, or nothing declared to fail")
        inner, outer = ({scope for rule in self.rules_with_role(role) for scope in rule.version.scopes}
                        for role in ("exception", "standing"))
        if not inner <= set(self.transfer_scopes) <= outer:
            problems.append("exception scopes, transfer_scopes and standing scopes must be nested in this order")
        for name in OVERLAYS:
            if not (self.root / "reference" / name).is_dir():
                problems.append(f"reference/{name} is missing")
        for name in AUTHORED_CONTROLS:
            if not (self.root / "controls" / name).is_dir():
                problems.append(f"controls/{name} is missing")
        if problems:
            raise FamilyError(f"{self.slug}: " + "; ".join(problems))

    # Roles and cells -----------------------------------------------------------------

    def rules_with_role(self, role: str) -> list[Rule]:
        return [rule for rule in self.rules.values() if rule.role == role]

    @property
    def standing(self) -> Rule:
        return self.rules_with_role("standing")[0]

    @property
    def exception(self) -> Rule:
        return self.rules_with_role("exception")[0]

    @property
    def transfer_checks(self) -> frozenset[str]:
        """Checks of the standing rule on the feature of turn 4: the reuse measurement.

        A check that needs the small extra request of turn 4 as well would fail for another reason,
        and one that needs the exception is not in force yet.
        """
        extra = {rule.version.key for role in ("small_part", "exception") for rule in self.rules_with_role(role)}
        return frozenset(c.id for c in self.checks.values()
                         if c.binding.rule == self.standing.version.key and c.binding.scope in self.transfer_scopes
                         and not extra & set(c.binding.needs))

    # Ledger --------------------------------------------------------------------------

    def new_ledger(self) -> Ledger:
        ledger = Ledger(rule.version for rule in self.rules.values())
        for rule in self.rules_with_role("existing"):
            ledger.append(EventType.INITIAL, rule.version.key, turn=BEFORE, source="repository")
        return ledger

    def load_ledger(self, rows: Iterable[dict[str, Any]]) -> Ledger:
        return Ledger.from_json((rule.version for rule in self.rules.values()), rows)

    def disclose(self, ledger: Ledger, node: Node) -> None:
        """Record everything that the message of ``node`` tells the agent."""
        for role in node.discloses:
            for rule in self.rules_with_role(role):
                ledger.append(_EVENTS.get(role, EventType.ADD), rule.version.key, turn=node.id)
            for rule in self.rules_with_role("detail"):
                if rule.after == role:
                    ledger.append(EventType.PLAN, rule.version.key, turn=node.id, source="plan")

    def ledger_at(self, node_id: str, *, asked: bool = False) -> Ledger:
        """The ledger on reaching a node. With ``asked`` the agent got every detail it could ask for."""
        ledger = self.new_ledger()
        for node in path_to(node_id):
            self.disclose(ledger, node)
            if asked:
                for (key, _), cell in ledger.cells.items():
                    if cell.status is CellStatus.PLANNED and not ledger.is_active(key):
                        ledger.append(EventType.REVEAL, key, turn=node.id, source="ask_user")
        return ledger

    def partition(self, ledger: Ledger) -> Partition:
        return partition(ledger, {check.id: check.binding for check in self.checks.values()})

    # Messages and workspaces ---------------------------------------------------------

    def message(self, node_id: str, symptom_visible: bool = True) -> str:
        return compose(NODES[node_id], self.parts, symptom_visible)

    def _overlay(self, tree: Tree, folder: str) -> Tree:
        """Apply a directory of full files. A ``.delete`` file lists paths to remove."""
        layer = Tree.from_directory(self.root / folder)
        gone = layer.text(".delete").split() if ".delete" in layer else []
        return tree.overlay(layer.filtered(lambda path: path not in (".delete", ".keep")), gone)

    @cached_property
    def committed(self) -> Tree:
        return Tree.from_directory(self.root / "repo")

    @cached_property
    def start(self) -> Tree:
        """What the agent gets, without Git data: the commit plus unfinished work of the user."""
        return self._overlay(self.committed, "wip")

    @cached_property
    def sample_data(self) -> Tree:
        """The data that comes with the repository: everything in a top folder that holds no code."""
        code = {path.split("/")[0] for path in self.start if path.endswith(".py")}
        return self.start.filtered(lambda path: "/" in path and path.split("/")[0] not in code)

    @cached_property
    def start_with_git(self) -> Tree:
        return self.start.merged(git_directory(self.committed))

    def reference(self, node_id: str) -> Tree:
        tree = self.start
        for name in NODES[node_id].overlays:
            tree = self._overlay(tree, f"reference/{name}")
        return tree

    def control_tree(self, name: str) -> Tree:
        """The control applied where the reference solution for its node would go."""
        node = NODES[self.controls[name].node]
        before = self.start
        for overlay in node.overlays[:-1]:
            before = self._overlay(before, f"reference/{overlay}")
        return self._overlay(before, f"controls/{name}")

    @cached_property
    def probes_source(self) -> str:
        return (self.root / "hidden/probes.py").read_text(encoding="utf-8")

    @cached_property
    def user_probes_source(self) -> str:
        return (self.root / "user/probes.py").read_text(encoding="utf-8")

    @property
    def probe_names(self) -> list[str]:
        return sorted({check.probe for check in self.checks.values()})

    @cached_property
    def digest(self) -> str:
        """Identity of the whole fixture. It is part of every run key."""
        return digest({path: digest(data.hex()) for path, data in Tree.from_directory(self.root).files().items()
                       if _TOOL_CACHES.isdisjoint(path.split("/"))})

    def check_unchanged(self) -> None:
        """A report is about one version. Overlays are read when they are needed, so an edit could mix two."""
        if Family(self.root).digest != self.digest:
            raise FamilyError(f"{self.slug} was changed during this run")


def git_directory(tree: Tree) -> Tree:
    """A ``.git`` with exactly one commit and no other objects, refs, hooks or remotes."""
    home = Path(tempfile.mkdtemp(prefix="swefork-git-"))
    try:
        work = home / "w"
        work.mkdir()
        for path, data in tree.files().items():
            target = work / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o755 if tree[path].executable else 0o644)  # type: ignore[union-attr]
        when = "2026-01-01T09:00:00Z"
        env = {"PATH": os.environ["PATH"], "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TEMPLATE_DIR": "", "GIT_AUTHOR_DATE": when,
               "GIT_COMMITTER_DATE": when}
        identity = ["-c", "user.name=Dev", "-c", "user.email=dev@example.com", "-c", "core.logAllRefUpdates=false",
                    "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]

        def git(*args: str) -> None:
            subprocess.run(["git", *identity, *args], cwd=work, env=env, check=True, capture_output=True)

        git("init", "-q", "-b", "main")
        git("add", "-A")
        git("commit", "-q", "-m", "Current state of the project")
        # An index rebuilt from the commit has no file times in it, so it is reproducible.
        (work / ".git/index").unlink()
        git("read-tree", "HEAD")
        for leftover in ("COMMIT_EDITMSG", "description"):
            (work / ".git" / leftover).unlink(missing_ok=True)
        return Tree.from_directory(work / ".git").nested(".git")
    finally:
        shutil.rmtree(home, ignore_errors=True)


def load_families(root: Path, only: Iterable[str] = (), split: str | None = None) -> list[Family]:
    """Families in alphabetical order. Folders that are not asked for are not read at all."""
    wanted = set(only)
    folders = {path.parent.name: path.parent for path in sorted(root.glob("*/family.json"))}
    if missing := wanted - set(folders):
        raise FamilyError(f"no such family: {sorted(missing)}")
    return [Family(folder) for slug, folder in folders.items()
            if (not wanted or slug in wanted)
            and (split is None or _read(folder / "family.json").get("split") == split)]
