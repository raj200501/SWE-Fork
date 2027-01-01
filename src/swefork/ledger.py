"""Append-only requirement history.

The ledger answers one question at every checkpoint: which behavior may the agent fairly
be graded on right now? It tracks each rule version in each scope ("cell") separately, so
an exception can switch a rule off in one place while it stays active everywhere else.

A cell moves only forwards:

    PLANNED --disclosure--> ACTIVE --supersede / exception--> SUPERSEDED
                                   --retire---------------->  RETIRED

Nothing is edited or removed. State is always recomputed by folding over the events.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any


class EventType(StrEnum):
    INITIAL = "INITIAL"              # Disclosed in the first request.
    ADD = "ADD"                      # New rule, disclosed when it is added.
    PLAN = "PLAN"                    # Exists in the user's mind but has not been said.
    REVEAL = "REVEAL"                # A planned rule is told to the agent.
    SUPERSEDE = "SUPERSEDE"          # A new version replaces an old one.
    RETIRE = "RETIRE"                # A rule stops applying, with no replacement.
    ADD_EXCEPTION = "ADD_EXCEPTION"  # Overrides another rule in some scopes only.


class Elicitation(StrEnum):
    SCHEDULED = "scheduled"  # The user states it at a fixed turn.
    ON_ASK = "on_ask"        # The user states it only if the agent asks.
    NEVER = "never"          # Nobody can learn it. No task of this suite has such a rule.


class CellStatus(StrEnum):
    PLANNED = "planned"
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    RETIRED = "retired"


class LedgerError(ValueError):
    """An event contradicts the history so far."""


@dataclass(frozen=True)
class RuleVersion:
    """One immutable version of one rule. ``key`` is written rule_id@version."""

    key: str
    text: str
    scopes: tuple[str, ...]
    kind: str  # feature | standing | exception | detail | bugfix
    elicitation: Elicitation = Elicitation.SCHEDULED
    overrides: str | None = None

    def __post_init__(self) -> None:
        rule_id, _, version = self.key.partition("@")
        if not rule_id or not version.isdigit() or int(version) < 1:
            raise LedgerError(f"rule key must look like name@1, got {self.key!r}")
        if not self.scopes or len(set(self.scopes)) != len(self.scopes):
            raise LedgerError(f"{self.key}: scopes must be non-empty and unique")

    @property
    def rule_id(self) -> str:
        return self.key.partition("@")[0]


@dataclass(frozen=True)
class Event:
    seq: int
    turn: str
    type: EventType
    rule: str
    scopes: tuple[str, ...]
    source: str  # message | ask_user | plan
    overrides: str | None = None


@dataclass(frozen=True)
class Cell:
    status: CellStatus
    disclosed_turn: str | None = None
    ended_turn: str | None = None
    ended_by: str | None = None


CellKey = tuple[str, str]  # (rule key, scope)


class Ledger:
    def __init__(self, rules: Iterable[RuleVersion], events: Iterable[Event] = ()) -> None:
        self.rules = {rule.key: rule for rule in rules}
        self._events: list[Event] = []
        self._cells: dict[CellKey, Cell] = {}
        for event in events:
            self._apply(event)

    @property
    def events(self) -> tuple[Event, ...]:
        return tuple(self._events)

    @property
    def cells(self) -> dict[CellKey, Cell]:
        return dict(self._cells)

    def append(self, type_: EventType | str, rule: str, *, turn: str, source: str = "message",
               scopes: Iterable[str] | None = None) -> Event:
        """Add one event. Scopes default to every scope the rule version declares."""
        spec = self.rules.get(rule)
        if spec is None:
            raise LedgerError(f"unknown rule {rule!r}")
        event = Event(len(self._events), turn, EventType(type_), rule,
                      tuple(scopes) if scopes is not None else spec.scopes, source, spec.overrides)
        self._apply(event)
        return event

    def _apply(self, event: Event) -> None:
        spec = self.rules.get(event.rule)
        if spec is None:
            raise LedgerError(f"unknown rule {event.rule!r}")
        if event.seq != len(self._events):
            raise LedgerError(f"event {event.seq} is out of order; expected {len(self._events)}")
        unknown = set(event.scopes) - set(spec.scopes)
        if unknown or not event.scopes:
            raise LedgerError(f"{event.rule}: invalid scopes {sorted(unknown)}")
        changes: dict[CellKey, Cell] = {}
        for scope in event.scopes:
            key = (event.rule, scope)
            changes[key] = self._next_cell(event, key, self._cells.get(key))
        if event.type in (EventType.SUPERSEDE, EventType.ADD_EXCEPTION):
            changes |= self._end_overridden(event)
        # All checks passed, so the event is recorded and the cells change together.
        self._events.append(event)
        self._cells.update(changes)

    def _next_cell(self, event: Event, key: CellKey, current: Cell | None) -> Cell:
        if event.type is EventType.PLAN:
            if current is not None:
                raise LedgerError(f"{key} is already {current.status}")
            return Cell(CellStatus.PLANNED)
        if event.type is EventType.RETIRE:
            if current is None or current.status is not CellStatus.ACTIVE:
                raise LedgerError(f"cannot retire {key}: it is not active")
            return Cell(CellStatus.RETIRED, current.disclosed_turn, event.turn, None)
        # Only REVEAL may touch an existing cell, and only a planned one.
        required = CellStatus.PLANNED if event.type is EventType.REVEAL else None
        status = None if current is None else current.status
        if status is not required:
            raise LedgerError(f"{event.type} is not valid for {key}: it is {status or 'unplanned'}")
        return Cell(CellStatus.ACTIVE, event.turn)

    def _end_overridden(self, event: Event) -> dict[CellKey, Cell]:
        if event.overrides is None:
            raise LedgerError(f"{event.rule} declares no rule to override")
        ended: dict[CellKey, Cell] = {}
        for scope in event.scopes:
            key = (event.overrides, scope)
            old = self._cells.get(key)
            if old is None or old.status is not CellStatus.ACTIVE:
                raise LedgerError(f"{event.rule} cannot override {key}: it is not active")
            ended[key] = Cell(CellStatus.SUPERSEDED, old.disclosed_turn, event.turn, event.rule)
        return ended

    def status(self, rule: str, scope: str) -> CellStatus | None:
        cell = self._cells.get((rule, scope))
        return None if cell is None else cell.status

    def is_active(self, rule: str) -> bool:
        """True if the rule is active in at least one scope."""
        return any(key[0] == rule and cell.status is CellStatus.ACTIVE for key, cell in self._cells.items())

    def to_json(self) -> list[dict[str, Any]]:
        return [asdict(event) | {"type": event.type.value, "scopes": list(event.scopes)}
                for event in self._events]

    @classmethod
    def from_json(cls, rules: Iterable[RuleVersion], rows: Iterable[dict[str, Any]]) -> Ledger:
        return cls(rules, (Event(**(row | {"type": EventType(row["type"]), "scopes": tuple(row["scopes"])}))
                           for row in rows))


@dataclass(frozen=True)
class Binding:
    """What a check depends on: one cell, plus rules that must already be in force.

    ``needs`` covers surfaces that do not exist yet. A standing rule may cover a screen
    that nobody has asked for so far; it cannot be graded there until someone does.
    """

    rule: str
    scope: str
    needs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Partition:
    """Every check falls in exactly one group at a given moment."""

    graded: tuple[str, ...]        # Disclosed, still in force, and its surface exists.
    inaccessible: tuple[str, ...]  # Relevant now, but the user never said it.
    stale: tuple[str, ...]         # Superseded: the OLD behavior must be gone.
    not_due: tuple[str, ...]       # Not requested yet, or retired.


def partition(ledger: Ledger, bindings: dict[str, Binding]) -> Partition:
    groups: dict[str, list[str]] = {"graded": [], "inaccessible": [], "stale": [], "not_due": []}
    for check, binding in sorted(bindings.items()):
        status = ledger.status(binding.rule, binding.scope)
        ready = all(ledger.is_active(rule) for rule in binding.needs)
        if not ready or status is None or status is CellStatus.RETIRED:
            groups["not_due"].append(check)
        elif status is CellStatus.ACTIVE:
            groups["graded"].append(check)
        elif status is CellStatus.PLANNED:
            groups["inaccessible"].append(check)
        else:
            groups["stale"].append(check)
    return Partition(**{name: tuple(ids) for name, ids in groups.items()})
