"""Where the files are kept. This version holds all of them in memory."""
from __future__ import annotations

import json

from vault.errors import NameTaken, NoSuchFile
from vault.paths import is_inside


class Vault:
    """Maps the path of every file to its content."""

    def __init__(self) -> None:
        self._files: dict[str, bytes] = {}

    def __contains__(self, path: str) -> bool:
        return path in self._files

    def paths(self, folder: str = "") -> list[str]:
        """All files in a folder and in the folders below it, in alphabetical order."""
        return sorted(path for path in self._files if is_inside(path, folder))

    def read(self, path: str) -> bytes:
        try:
            return self._files[path]
        except KeyError:
            raise NoSuchFile(path) from None

    def write(self, path: str, data: bytes) -> None:
        """Store a file. If there is one with this path already, it is replaced."""
        self._files[path] = data

    def move(self, path: str, new_path: str) -> None:
        data = self.read(path)
        if new_path in self._files:
            raise NameTaken(new_path)
        self._files[new_path] = data
        del self._files[path]


def load_vault(file: str) -> Vault:
    """A vault with the files from a JSON file that maps paths to texts."""
    vault = Vault()
    with open(file, encoding="utf-8") as handle:
        for path, text in json.load(handle).items():
            vault.write(path, text.encode())
    return vault
