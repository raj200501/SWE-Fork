"""A whole folder in one piece, for people who need more than one file."""
from __future__ import annotations

from dataclasses import dataclass

from vault.paths import join, name_of
from vault.storage import Vault


@dataclass(frozen=True)
class Archive:
    name: str
    entries: list[tuple[str, bytes]]  # Name and content of each file, such as ("photos/hall.jpg", b"...").
    template: bool = False            # One of our own packages to start a new project with.


def pack(vault: Vault, folder: str) -> Archive:
    """All files of a folder. Their names in the archive begin below that folder."""
    start = len(join(folder, ""))
    return Archive(name_of(folder) or "vault", [(path[start:], vault.read(path)) for path in vault.paths(folder)])
