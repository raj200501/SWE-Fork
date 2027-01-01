"""The page that shows what is in a folder."""
from __future__ import annotations

from vault.paths import folder_of, join, name_of
from vault.storage import Vault


def subfolders(vault: Vault, folder: str) -> list[str]:
    """Paths of the folders directly in this folder, in alphabetical order."""
    start = len(join(folder, ""))
    names = {path[start:].partition("/")[0] for path in vault.paths(folder) if "/" in path[start:]}
    return [join(folder, name) for name in sorted(names)]


def folder_page(vault: Vault, folder: str = "") -> dict[str, list[str]]:
    """Names of the folders and files directly in this folder."""
    return {"folders": [name_of(path) for path in subfolders(vault, folder)],
            "files": [name_of(path) for path in vault.paths(folder) if folder_of(path) == folder]}
