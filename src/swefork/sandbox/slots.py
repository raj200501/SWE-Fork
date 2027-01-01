"""A limit on verifier containers that holds across all processes on this machine.

Several workers may grade at once. Without a shared limit they would slow each other down
until honest probes hit their time limit. Locks are released by the kernel if a process dies.
"""
from __future__ import annotations

import contextlib
import fcntl
import os
import random
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

SLOTS = max(2, int((os.cpu_count() or 2) * 1.5))
_FOLDER = Path(tempfile.gettempdir()) / f"swefork-slots-{os.getuid()}"


@contextlib.contextmanager
def container_slot(slots: int = SLOTS, folder: Path = _FOLDER) -> Iterator[int]:
    folder.mkdir(mode=0o700, exist_ok=True)
    while True:
        for index in range(slots):
            handle = os.open(folder / f"{index}.lock", os.O_RDWR | os.O_CREAT, 0o600)
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(handle)
                continue
            try:
                yield index
            finally:
                os.close(handle)
            return
        time.sleep(random.uniform(0.04, 0.12))  # Many processes may wait here for a long time.
