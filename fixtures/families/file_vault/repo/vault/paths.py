"""Helpers for paths such as `clients/rowan/brief.pdf`. The top level is the empty text."""
from __future__ import annotations


def join(folder: str, name: str) -> str:
    return f"{folder}/{name}" if folder else name


def folder_of(path: str) -> str:
    return path.rpartition("/")[0]


def name_of(path: str) -> str:
    return path.rpartition("/")[2]


def is_inside(path: str, folder: str) -> bool:
    """Is this path in the folder or anywhere below it?"""
    return not folder or path.startswith(folder + "/")
