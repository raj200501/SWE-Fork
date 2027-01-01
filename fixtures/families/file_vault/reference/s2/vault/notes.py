"""Notes that people write on the website. Each one is a text file in the vault."""
from __future__ import annotations

from vault.paths import checked_path, folder_of, name_of
from vault.storage import Vault


def save_note(vault: Vault, folder: str, title: str, text: str) -> str:
    """Save a note in a folder and return its path. A note with the same title is replaced.

    The title is the name of the file, so it can have folders in it: `visits/March`.
    """
    path = checked_path(folder, f"{title}.txt")
    vault.write(path, text.encode())
    return path


def notes_in(vault: Vault, folder: str) -> dict[str, str]:
    """Title and text of the notes directly in a folder."""
    return {name_of(path).removesuffix(".txt"): vault.read(path).decode()
            for path in vault.paths(folder) if folder_of(path) == folder and path.endswith(".txt")}
