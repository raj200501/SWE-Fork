"""How fast does this machine grade, and what does a fork cost? To be run while nothing else is running."""
from __future__ import annotations

import os
import platform
import statistics
import tempfile
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from swefork.checkpoints import Store
from swefork.families import Family
from swefork.sandbox.agent_box import AgentBox
from swefork.sandbox.docker import docker
from swefork.sandbox.slots import SLOTS
from swefork.sandbox.verifier import observe

GRADED_AT = "t5.superseded"  # The most complete workspace.
FORKED_AT = "t3"
WIDTHS = (1, 2, 4, 6)


def machine() -> dict[str, Any]:
    pages, size = os.sysconf("SC_PHYS_PAGES"), os.sysconf("SC_PAGE_SIZE")
    version = docker("version", "--format", "{{.Server.Version}}", timeout=20).stdout.decode().strip()
    return {"cpus": os.cpu_count(), "memory_gb": round(pages * size / 1e9, 1), "docker": version,
            "python": platform.python_version(), "load_before": round(os.getloadavg()[0], 2)}


def _seconds(action: Callable[[], object]) -> float:
    started = time.monotonic()
    action()
    return time.monotonic() - started


def grading(families: Sequence[Family]) -> list[dict[str, Any]]:
    """Grade the same correct workspaces with more and more containers side by side."""
    work = [(family, family.reference(GRADED_AT)) for family in families]
    probes = sum(len(family.probe_names) for family in families)
    rows = []
    for width in (w for w in WIDTHS if w <= SLOTS):
        seconds = _seconds(lambda w=width: [observe(tree, family.probes_source, family.probe_names, parallel=w)
                                            for family, tree in work])
        rows.append({"containers": width, "turns": len(work), "probes": probes, "seconds": round(seconds, 2),
                     "turns_per_hour": round(3600 * len(work) / seconds, 1)})
    return rows


def forking(family: Family, branches: Sequence[int] = (1, 2, 4, 8)) -> dict[str, Any]:
    """Save a state, and start several independent branches from it at the same time."""
    with tempfile.TemporaryDirectory() as folder:
        store = Store(Path(folder) / "store")
        tree = family.start_with_git.overlay(dict(family.reference(FORKED_AT).items())).nested("workspace")
        # A store writes the same content only once, so every save gets a new one.
        saving = [_seconds(lambda n=n: Store(Path(folder) / f"new{n}").put_tree(tree)) for n in range(5)]
        name = store.put_tree(tree)
        size = sum(path.stat().st_size for path in (Path(folder) / "store").rglob("*") if path.is_file())

        def branch(_: int) -> None:
            with AgentBox(store.get_tree(name)) as box:
                assert box.bash("git status --short").exit_code == 0

        rows = []
        for count in branches:
            with ThreadPoolExecutor(count) as pool:
                rows.append({"branches": count, "seconds": round(_seconds(lambda p=pool, n=count: list(
                    p.map(branch, range(n)))), 2)})
    return {"save_seconds": round(statistics.median(saving), 4), "bytes": size, "start": rows}


def run(families: Sequence[Family]) -> dict[str, Any]:
    return {"machine": machine(), "families": [family.slug for family in families], "grading": grading(families),
            "forking": forking(families[0])}
