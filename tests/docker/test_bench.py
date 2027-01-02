"""The benchmark is run once, at the end of an experiment. This shows that it still works, with a few probes only."""
from __future__ import annotations

from pathlib import Path

import pytest

from swefork import bench
from swefork.families import load_families

pytestmark = pytest.mark.docker
FAMILY, = load_families(Path(__file__).parents[2] / "fixtures" / "families", ["helpdesk_portal"])


def test_grading_and_forking_are_timed(monkeypatch):
    seen = []

    def observe_three(tree, source, names, parallel):
        found = bench_observe(tree, source, names[:3], parallel=parallel)
        seen.append([observation.status for observation in found.values()])

    bench_observe = bench.observe
    monkeypatch.setattr(bench, "observe", observe_three)
    monkeypatch.setattr(bench, "WIDTHS", (1, 3, 1_000))  # More containers than the machine may run are left out.

    rows = bench.grading([FAMILY])
    assert seen == [["ok"] * 3] * 2
    assert [(row["containers"], row["turns"], row["probes"]) for row in rows] == \
        [(width, 1, len(FAMILY.probe_names)) for width in (1, 3)]
    assert all(row["turns_per_hour"] == pytest.approx(3600 / row["seconds"], rel=0.02) for row in rows)

    fork = bench.forking(FAMILY, branches=(1, 2))
    assert [row["branches"] for row in fork["start"]] == [1, 2] and all(row["seconds"] > 0 for row in fork["start"])
    assert fork["save_seconds"] > 0 and fork["bytes"] > 1_000
    assert set(bench.machine()) == {"cpus", "memory_gb", "docker", "python", "load_before"}
