"""A whole folder in one piece, for people who need more than one file."""
from __future__ import annotations

from dataclasses import dataclass

from vault.paths import checked_path, clean_path, join, name_of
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


def unpack(vault: Vault, archive: Archive, folder: str | None = None) -> list[str]:
    """Put all files of an archive into a folder and return their paths.

    Files that are there already are replaced. Without a folder, the archive gets one with its own name.
    """
    if not archive.entries:
        raise ValueError(f"{archive.name} is empty")
    folder = archive.name if folder is None else folder
    path_for = clean_path if archive.template else checked_path  # Our own packages can have files of any type.
    # Look at every name before the first file is stored.
    files = {path_for(folder, name): data for name, data in archive.entries}
    for path, data in files.items():
        vault.write(path, data)
    return list(files)
