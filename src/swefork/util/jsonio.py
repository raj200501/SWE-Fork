"""Canonical JSON, content hashes and atomic writes.

Every identifier in the project (run keys, checkpoint ids, frozen matrices) is a
SHA-256 over canonical JSON, so equal content always has an equal name.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any


def _bytes(text: str) -> bytes:
    """Half an emoji, which submitted code can return, has no UTF-8 form. As an escape it is valid JSON."""
    return text.encode("utf-8", "backslashreplace")


def canonical(value: Any) -> bytes:
    """Serialize to one byte string per value: sorted keys, no spaces, no NaN."""
    return _bytes(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False))


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest(value: Any) -> str:
    return sha256_hex(canonical(value))


def read_json(path: Path | str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_atomic(path: Path | str, data: bytes, *, exclusive: bool = False) -> None:
    """Write through a temporary file in the same directory, then rename.

    With ``exclusive`` the target must not exist yet; that is how attempt records
    stay append-only.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp, 0o644)
        if exclusive:
            os.link(temp, path)  # Atomic, and raises FileExistsError if taken.
        else:
            os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def append_line(path: Path | str, value: Any) -> None:
    """Add one record to a JSON Lines file. Callers serialize access themselves."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "ab") as stream:
        stream.write(canonical(value) + b"\n")


def read_lines(path: Path | str) -> list[Any]:
    """The entries of a JSON Lines file, or nothing if there is no file yet."""
    path = Path(path)
    # As bytes, because text would also break at a few rare characters that are written as they are.
    return [json.loads(line) for line in path.read_bytes().splitlines()] if path.exists() else []


def write_json(path: Path | str, value: Any, *, exclusive: bool = False) -> None:
    text = json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    write_atomic(path, _bytes(text), exclusive=exclusive)
