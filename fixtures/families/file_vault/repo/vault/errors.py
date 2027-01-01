"""Errors that the website shows to people."""
from __future__ import annotations


class VaultError(Exception):
    """Something that a person wants to do is not possible."""


class NoSuchFile(VaultError):
    """There is no file with this path."""


class NameTaken(VaultError):
    """Another file already has this path."""
