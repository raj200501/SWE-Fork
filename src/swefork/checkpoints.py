"""Content-addressed storage for workspaces and complete episode states.

The name of every object is the hash of its content, and it is checked again on reading.
Two branches that name the same parent therefore start from exactly the same state:
files, conversation, ledger, what the user has seen and done, and what was used so far.
"""
from __future__ import annotations

import gzip
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from swefork.sandbox.tree import Limits, Tree
from swefork.util.jsonio import canonical, sha256_hex, write_atomic


class CorruptStore(RuntimeError):
    """An object does not match its name."""


@dataclass
class State:
    """Everything that makes up an episode between two turns."""

    family: str
    family_digest: str
    tree: str                                   # Digest of workspace, home and tmp together.
    path: list[str] = field(default_factory=list)              # Turns completed so far.
    contents: list[dict[str, Any]] = field(default_factory=list)  # The conversation, as sent to the model.
    ledger: list[dict[str, Any]] = field(default_factory=list)
    user: dict[str, Any] = field(default_factory=dict)          # What the user has seen and been asked.
    spent: dict[str, int] = field(default_factory=dict)
    turn: dict[str, Any] | None = None          # Only in a suspended turn: how far it got.

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


class Store:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _write(self, folder: str, name: str, suffix: str, data: bytes) -> None:
        path = self.root / folder / (name + suffix)
        if not path.exists():
            write_atomic(path, data)

    def put_tree(self, tree: Tree) -> str:
        digest = tree.digest
        self._write("trees", digest, ".tar.gz", tree.to_gzip())
        return digest

    def get_tree(self, digest: str) -> Tree:
        # Trees were size-checked on creation; the limit here only guards against corruption.
        wide = Limits(max_entries=50_000, max_total_bytes=256 << 20)
        tree = Tree.from_gzip((self.root / "trees" / f"{digest}.tar.gz").read_bytes(), wide)
        if tree.digest != digest:
            raise CorruptStore(f"tree {digest} does not match its name")
        return tree

    def put_state(self, state: State) -> str:
        data = canonical(state.to_json())
        name = sha256_hex(data)
        self._write("states", name, ".json.gz", gzip.compress(data, 9, mtime=0))
        return name

    def get_state(self, name: str) -> State:
        data = gzip.decompress((self.root / "states" / f"{name}.json.gz").read_bytes())
        if sha256_hex(data) != name:
            raise CorruptStore(f"state {name} does not match its name")
        return State(**json.loads(data))
