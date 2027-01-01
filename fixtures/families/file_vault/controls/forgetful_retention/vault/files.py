"""What people can do with a single file."""
from __future__ import annotations

from posixpath import splitext

from vault.paths import checked_path, folder_of, join, name_of
from vault.storage import Vault


def download(vault: Vault, path: str) -> tuple[str, bytes]:
    """The file name for the browser, and the content."""
    return name_of(path), vault.read(path)


def upload(vault: Vault, folder: str, name: str, data: bytes) -> str:
    """Store a file in a folder and return its path. The name can have folders in it.

    If the name is taken, the file gets the lowest free number, as in `brief (2).pdf`.
    """
    path = _free_path(vault, folder, name)
    vault.write(path, data)
    return path


def rename(vault: Vault, path: str, new_name: str) -> str:
    """Give a file another name in its folder and return the new path.

    The new name can have folders in it: `old/brief.pdf` puts the file into a subfolder.
    """
    new_path = checked_path(folder_of(path), new_name)
    vault.move(path, new_path)
    return new_path


def _free_path(vault: Vault, folder: str, name: str) -> str:
    """The path for a new file, with the first free number if the name is taken."""
    stem, ending = splitext(name)
    free, number = join(folder, name), 2
    while free in vault:
        free = join(folder, f"{stem} ({number}){ending}")
        number += 1
    return free
