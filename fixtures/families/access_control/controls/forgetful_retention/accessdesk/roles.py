"""Roles and the actions that come with them."""
from __future__ import annotations

from collections.abc import Iterable


class Roles:
    def __init__(self) -> None:
        self._actions: dict[str, frozenset[str]] = {}
        self._includes: dict[str, tuple[str, ...]] = {}

    def define(self, name: str, actions: Iterable[str], includes: Iterable[str] = ()) -> None:
        """Roles may be defined in any order, so ``includes`` can name one that comes later."""
        self._actions[name] = frozenset(actions)
        self._includes[name] = tuple(includes)

    def actions_of(self, name: str) -> frozenset[str]:
        """What people with this role may do. A role that is not defined may do nothing."""
        seen: set[str] = set()
        todo = [name]
        while todo:
            role = todo.pop()
            if role not in seen:
                seen.add(role)
                todo.extend(self._includes.get(role, ()))
        return frozenset(action for role in seen for action in self._actions.get(role, ()))
