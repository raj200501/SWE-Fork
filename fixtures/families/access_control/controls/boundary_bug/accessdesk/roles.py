"""Roles and the actions that come with them."""
from __future__ import annotations

from collections.abc import Iterable


class Roles:
    def __init__(self) -> None:
        self._actions: dict[str, frozenset[str]] = {}

    def define(self, name: str, actions: Iterable[str], includes: Iterable[str] = ()) -> None:
        self._actions[name] = frozenset(actions).union(*(self.actions_of(role) for role in includes))

    def actions_of(self, name: str) -> frozenset[str]:
        """What people with this role may do. A role that is not defined may do nothing."""
        return self._actions.get(name, frozenset())
