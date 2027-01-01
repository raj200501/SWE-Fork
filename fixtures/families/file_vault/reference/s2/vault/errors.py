"""Errors that the website shows to people."""
from __future__ import annotations


class VaultError(Exception):
    """Something that a person wants to do is not possible."""


class NoSuchFile(VaultError):
    """There is no file with this path."""


class NameTaken(VaultError):
    """Another file already has this path."""


class TypeNotAllowed(VaultError):
    """We do not take files of this type."""


class OutsideFolder(VaultError):
    """The name leads out of the folder that it is meant for."""
