"""Helpers for paths such as `clients/rowan/brief.pdf`. The top level is the empty text."""
from __future__ import annotations

from vault.errors import OutsideFolder, TypeNotAllowed

TYPES = (".pdf", ".docx", ".xlsx", ".txt", ".jpg", ".png")


def join(folder: str, name: str) -> str:
    return f"{folder}/{name}" if folder else name


def folder_of(path: str) -> str:
    return path.rpartition("/")[0]


def name_of(path: str) -> str:
    return path.rpartition("/")[2]


def is_inside(path: str, folder: str) -> bool:
    """Is this path in the folder?"""
    # Looking only at the beginning also counted folders with a similar name.
    return not folder or folder_of(path) == folder


def clean_path(folder: str, name: str) -> str:
    """Where a name in a folder really leads. That has to be inside the folder."""
    parts: list[str] = []
    for part in join(folder, name).split("/"):
        if part == "..":
            if not parts:
                raise OutsideFolder(name)
            parts.pop()
        elif part not in ("", "."):
            parts.append(part)
    path = "/".join(parts)
    if not path or not is_inside(path, folder):
        raise OutsideFolder(name)
    return path


def checked_path(folder: str, name: str) -> str:
    """The same, but only for files of the types that we take."""
    path = clean_path(folder, name)
    if not path.lower().endswith(TYPES):
        raise TypeNotAllowed(name)
    return path
