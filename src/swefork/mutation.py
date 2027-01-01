"""How much do the hidden checks notice? A mutation test of the reference solutions.

The gates show that checks are fair and that known mistakes fail. They do not show what else
would slip through. Here the reference solution is changed in one small place at a time, only
in lines that it added to the repository, and we count how often a check that is in force
fails. Some of these changes make no difference to anybody, so the share is a lower bound.
"""
from __future__ import annotations

import ast
import difflib
import random
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import PurePath
from typing import Any

from swefork.families import Family
from swefork.grading import grade, verdicts_for
from swefork.sandbox.tree import File, Tree
from swefork.sandbox.verifier import ProbeLimits, observe_trusted

NODE = "t5.superseded"  # The end of the main path: all five turns are done.
SWAPS: dict[type[ast.AST], type[ast.AST]] = {
    ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
    ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.And: ast.Or, ast.Or: ast.And,
    ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.FloorDiv, ast.FloorDiv: ast.Mult}
SILENT_ARGUMENTS = {"key", "reverse"}  # Without them a call still works, but the order is another one.


@dataclass(frozen=True)
class Change:
    path: str
    line: int
    before: str
    after: str
    source: str  # The whole file with this one change.


def _with(node: ast.AST, **fields: Any) -> ast.AST:
    return type(node)(**(dict(ast.iter_fields(node)) | fields))


def _is_text(node: ast.AST) -> bool:
    return isinstance(node, ast.JoinedStr) or (isinstance(node, ast.Constant) and isinstance(node.value, str))


def _variants(node: ast.AST) -> Iterator[ast.AST]:
    """Copies of ``node`` with one small change that leaves a valid program."""
    match node:
        case ast.Compare(ops=ops):
            for i, op in enumerate(ops):
                yield _with(node, ops=[*ops[:i], SWAPS[type(op)](), *ops[i + 1:]])
        case ast.BinOp(left=left, right=right) if _is_text(left) or _is_text(right):
            return
        case ast.BoolOp(op=op) | ast.BinOp(op=op) | ast.AugAssign(op=op) if type(op) in SWAPS:
            yield _with(node, op=SWAPS[type(op)]())
        case ast.UnaryOp(op=ast.Not(), operand=operand):
            yield operand
        case (ast.If(test=test) | ast.While(test=test) | ast.IfExp(test=test)) if isinstance(
                test, ast.Name | ast.Attribute | ast.Call | ast.Subscript | ast.NamedExpr):
            yield _with(node, test=ast.UnaryOp(ast.Not(), test))
        case ast.comprehension(ifs=ifs):
            for i in range(len(ifs)):
                yield _with(node, ifs=[*ifs[:i], *ifs[i + 1:]])
        case ast.Constant(value=bool() as value):
            yield ast.Constant(not value)
        case ast.Constant(value=int() as value):
            yield ast.Constant(value + 1)
        case ast.Call(keywords=keywords):
            for i, keyword in enumerate(keywords):
                if keyword.arg in SILENT_ARGUMENTS:
                    yield _with(node, keywords=[*keywords[:i], *keywords[i + 1:]])
        case ast.Expr(value=ast.Call()):
            yield ast.Pass()
        case ast.Break():
            yield ast.Continue()
        case ast.Continue():
            yield ast.Break()


def _places(node: ast.AST) -> Iterator[ast.AST]:
    """Every node below ``node`` in a fixed order, without type annotations."""
    yield node
    for name, value in ast.iter_fields(node):
        if name not in ("annotation", "returns"):
            for child in value if isinstance(value, list) else [value]:
                if isinstance(child, ast.AST):
                    yield from _places(child)


class _Swap(ast.NodeTransformer):
    def __init__(self, old: ast.AST, new: ast.AST) -> None:
        self.old, self.new = old, new

    def visit(self, node: ast.AST) -> ast.AST:
        return self.new if node is self.old else self.generic_visit(node)


def _shown(node: ast.AST) -> str:
    return ast.unparse(node.test if isinstance(node, ast.If | ast.While) else node).strip()


def added_lines(before: str, after: str) -> set[int]:
    """Numbers of the lines of ``after`` that are new or different."""
    steps = difflib.SequenceMatcher(None, before.splitlines(), after.splitlines(), autojunk=False).get_opcodes()
    return {n + 1 for what, _, _, start, end in steps if what != "equal" for n in range(start, end)}


def changes_of(path: str, before: str, after: str) -> Iterator[Change]:
    """Every small change of ``after`` in a line that ``before`` does not have."""
    lines = added_lines(before, after)
    for index, place in enumerate(list(_places(ast.parse(after)))):
        where = place.target if isinstance(place, ast.comprehension) else place
        line = getattr(where, "lineno", None)
        if line not in lines:
            continue
        for number in range(len(list(_variants(place)))):
            module = ast.parse(after)  # A fresh copy, because the swap changes it in place.
            old = list(_places(module))[index]
            new = list(_variants(old))[number]
            shown = _shown(old), _shown(new)
            yield Change(path, line, *shown, ast.unparse(_Swap(old, new).visit(module)) + "\n")


def _is_test(path: str) -> bool:
    return PurePath(path).name.startswith("test_") or "tests" in PurePath(path).parts


def changes_in(family: Family) -> list[Change]:
    done = family.reference(NODE)
    found: list[Change] = []
    for path in sorted(done):
        if path.endswith(".py") and not _is_test(path):
            found += changes_of(path, family.start.text(path) if path in family.start else "", done.text(path))
    return found


def mutation_test(family: Family, sample: int, seed: int, parallel: int = 3) -> dict[str, Any]:
    """Try a random sample of the changes. A change is noticed if any check in force fails."""
    done, ledger, found = family.reference(NODE), family.ledger_at(NODE), changes_in(family)
    chosen = random.Random(f"{seed}:{family.slug}").sample(found, min(sample, len(found)))

    def failed(tree: Tree) -> list[str]:
        seen = observe_trusted(tree, family.probes_source, family.probe_names, ProbeLimits(seconds=4))
        return sorted(grade(family, ledger, verdicts_for(family, seen)).violations)

    def with_change(change: Change) -> Tree:
        return done.overlay({change.path: File(change.source.encode())})

    if failed(done):
        raise ValueError(f"{family.slug}: the reference solution itself fails")
    with ThreadPoolExecutor(parallel) as pool:
        results = list(pool.map(lambda change: failed(with_change(change)), chosen))
    family.check_unchanged()
    return {"family": family.slug, "digest": family.digest, "node": NODE, "seed": seed, "possible": len(found),
            "changes": [{"file": c.path, "line": c.line, "before": c.before, "after": c.after, "failed": checks}
                        for c, checks in zip(chosen, results, strict=True)]}
