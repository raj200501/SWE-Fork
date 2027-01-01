"""Host-side judging. Expected values live here and in checks.json, never in a container.

A check names a probe, a place inside that probe's observation and a comparison. Judging is
a pure function of stored observations, so every result can be regraded offline.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from swefork.ledger import Binding
from swefork.sandbox.verifier import Observation

_MISSING = object()


class CheckError(ValueError):
    """A check is malformed. This is a task defect."""


def same(left: Any, right: Any) -> bool:
    """Deep equality without Python's 1 == True == 1.0 coercions.

    Line breaks at the end of a text are ignored: nobody sees them, and two good engineers
    would disagree about them. A check that needs them can use ``matches``.
    """
    if type(left) is not type(right):
        return False
    if isinstance(left, str):
        return left.rstrip("\r\n") == right.rstrip("\r\n")
    if isinstance(left, list):
        return len(left) == len(right) and all(same(a, b) for a, b in zip(left, right, strict=True))
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(same(left[k], right[k]) for k in left)
    return left == right


def _unordered(seen: Any, want: Any) -> bool:
    if not isinstance(seen, list) or len(seen) != len(want):
        return False
    left = list(seen)
    for item in want:
        index = next((i for i, other in enumerate(left) if same(other, item)), None)
        if index is None:
            return False
        del left[index]
    return True


def _approx(seen: Any, want: dict[str, float]) -> bool:
    number = isinstance(seen, int | float) and not isinstance(seen, bool)
    return number and abs(seen - want["value"]) <= want["tolerance"]


def _text(seen: Any, want: dict[str, list[str]]) -> bool:
    """Text must contain every ``contains`` item and no ``excludes`` item."""
    if not isinstance(seen, str) or any(item in seen for item in want.get("excludes", [])):
        return False
    return all(item in seen for item in want["contains"])


JUDGES: dict[str, Callable[[Any, Any], bool]] = {
    "equals": same,
    "equals_unordered": _unordered,
    "approx": _approx,
    "text": _text,
    "matches": lambda seen, want: isinstance(seen, str) and re.fullmatch(want, seen, re.DOTALL) is not None,
    "one_of": lambda seen, want: any(same(seen, item) for item in want),
}


@dataclass(frozen=True)
class Check:
    id: str
    binding: Binding
    probe: str
    path: str  # JSON pointer into the observation value, such as /value/ids.
    judge: str
    expected: Any
    note: str = ""
    weak: bool = False  # Exempt from the anti-forgery count, for example "raises ValueError".

    def __post_init__(self) -> None:
        if self.judge not in JUDGES:
            raise CheckError(f"{self.id}: unknown judge {self.judge!r}")
        if self.path and not self.path.startswith("/"):
            raise CheckError(f"{self.id}: path must be a JSON pointer")
        if self.judge == "text" and not self.expected.get("contains"):
            # "Does not mention X" alone would be satisfied by an empty answer.
            raise CheckError(f"{self.id}: a text check needs at least one required substring")
        if self.judge == "equals_unordered" and not isinstance(self.expected, list):
            raise CheckError(f"{self.id}: equals_unordered needs a list")

    @classmethod
    def from_json(cls, row: Mapping[str, Any]) -> Check:
        known = {"id", "rule", "scope", "needs", "probe", "path", "judge", "expected", "note", "weak"}
        if extra := set(row) - known:
            raise CheckError(f"{row.get('id')}: unknown fields {sorted(extra)}")
        binding = Binding(row["rule"], row["scope"], tuple(row.get("needs", ())))
        return cls(row["id"], binding, row["probe"], row.get("path", ""), row["judge"], row["expected"],
                   row.get("note", ""), bool(row.get("weak", False)))


def resolve(value: Any, pointer: str) -> Any:
    for part in pointer.split("/")[1:]:
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return _MISSING
    return value


@dataclass(frozen=True)
class Verdict:
    check: str
    passed: bool
    status: str  # Status of the underlying observation.
    seen: Any = field(default=None, compare=False)


def judge(check: Check, observation: Observation) -> Verdict:
    """Anything other than a clean observation with a matching value is not a pass."""
    if observation.status != "ok" or observation.raised is not None:
        reason = observation.status if observation.status != "ok" else f"raised {observation.raised}"
        return Verdict(check.id, False, reason)
    seen = resolve(observation.value, check.path)
    if seen is _MISSING:
        return Verdict(check.id, False, "missing", observation.value)  # Often the error that came instead.
    return Verdict(check.id, JUDGES[check.judge](seen, check.expected), "ok", seen)


def judge_all(checks: Iterable[Check], observations: Mapping[str, Observation]) -> dict[str, Verdict]:
    return {check.id: judge(check, observations[check.probe]) for check in checks}


# Answers that code could give without implementing anything.
BLANKET: tuple[Any, ...] = (True, False, None, 0, 1, -1, 0.0, 1.0, "", "ok", "OK", "error", [], {}, [[]], [None])
COMMON_ERRORS = ("ValueError", "KeyError", "TypeError", "PermissionError", "LookupError", "RuntimeError",
                 "NotImplementedError", "Exception", "AttributeError", "IndexError", "OSError", "FileNotFoundError")


def _forged(check: Check, answer: Any) -> Any:
    """An observation in which the submitted function always gives ``answer``."""
    parts = check.path.split("/")[1:]
    if not parts:
        return answer
    value = answer
    for part in reversed(parts[1:] if parts[0] in ("value", "raised") else parts):
        value = {part: value}
    return {"value": value} if parts[0] in ("value", "raised") else value


def forgeable_rules(checks: Iterable[Check], extra_errors: Iterable[str] = ()) -> dict[str, list[str]]:
    """Rule versions that some constant answer would satisfy completely.

    For each rule, every constant and every guessable exception name is tried against all of
    its checks. A rule is safe if at least one check rejects each of them. Checks marked
    ``weak`` do not count as protection, so a rule cannot rest on them alone.
    """
    groups: dict[str, list[Check]] = {}
    for check in checks:
        groups.setdefault(check.binding.rule, []).append(check)
    problems: dict[str, list[str]] = {}
    for rule, members in sorted(groups.items()):
        strong = [c for c in members if not c.weak]
        if not strong:
            problems[rule] = ["every check is marked weak"]
            continue
        found = [f"constant {answer!r}" for answer in BLANKET
                 if all(_accepts(c, _forged(c, answer)) for c in strong)]
        found += [f"always raises {name}" for name in (*COMMON_ERRORS, *extra_errors)
                  if all(_accepts(c, {"raised": name}) for c in strong)]
        if found:
            problems[rule] = found
    return problems


def _accepts(check: Check, value: Any) -> bool:
    return judge(check, Observation(check.probe, "ok", value)).passed
