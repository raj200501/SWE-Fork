"""The experiment matrix, and the jobs it expands to.

A matrix is a JSON file that is committed before the first scored request. It names every
family by content hash, so nothing that could change a result can change afterwards.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from swefork.engine import PROTOCOL, TurnLimits
from swefork.trajectory import CHECKPOINT, NODES, path_to
from swefork.util.jsonio import digest, read_json, sha256_hex


class MatrixError(ValueError):
    """The matrix cannot be run as it is."""


def path_to_checkpoint() -> set[str]:
    return {node.id for node in path_to(CHECKPOINT)}


@dataclass(frozen=True)
class ModelPlan:
    """``past`` tells who plays the turns up to the checkpoint.

    "own": the model itself. "reference": a script that plays the correct solution, for models
    whose free quota is too small for whole episodes. They take over at the fork.
    """

    id: str
    past: str = "own"
    thinking: str | None = None
    workers: int = 1

    def __post_init__(self) -> None:
        if self.past not in ("own", "reference"):
            raise MatrixError(f"{self.id}: past must be 'own' or 'reference'")

    def plays(self, node: str) -> bool:
        """Does the model itself play this turn, or does the script?"""
        return self.past == "own" or node not in path_to_checkpoint()


@dataclass(frozen=True)
class Stage:
    """One step of the collection order. Later stages run only when a model has quota left."""

    name: str
    reps: tuple[int, ...]
    nodes: tuple[str, ...]
    models: tuple[str, ...]


@dataclass(frozen=True)
class Job:
    """One turn of one episode."""

    model: str
    family: str
    rep: int
    node: str
    rank: int = field(default=0, compare=False)  # Position in the model's collection order.
    stage: str = field(default="", compare=False)

    @property
    def id(self) -> str:
        return f"{self.model}/{self.family}.r{self.rep}.{self.node}"

    @property
    def parent(self) -> str | None:
        above = NODES[self.node].parent
        return None if above is None else f"{self.model}/{self.family}.r{self.rep}.{above}"


@dataclass(frozen=True)
class Matrix:
    name: str
    seed: int
    families: dict[str, str]  # Slug to content hash.
    models: dict[str, ModelPlan]
    stages: tuple[Stage, ...]
    limits: TurnLimits
    stop_at: datetime
    sha256: str  # Of the file itself.

    @classmethod
    def load(cls, path: Path) -> Matrix:
        row = read_json(path)
        if row["protocol"] != PROTOCOL:
            raise MatrixError(f"matrix is for protocol {row['protocol']}, this code is protocol {PROTOCOL}. "
                              "Check out the commit named in its events.jsonl to run or resume it")
        models = {m["id"]: ModelPlan(**m) for m in row["models"]}
        stages = tuple(Stage(s["name"], tuple(s["reps"]), tuple(s["nodes"]), tuple(s.get("models", models)))
                       for s in row["stages"])
        seen: set[tuple[str, int, str]] = set()
        for stage in stages:
            if unknown := (set(stage.nodes) - set(NODES)) | (set(stage.models) - set(models)):
                raise MatrixError(f"stage {stage.name}: unknown {sorted(unknown)}")
            seen |= {(m, r, n) for m in stage.models for r in stage.reps for n in stage.nodes}
            for model, rep, node in [(m, r, n) for m in stage.models for r in stage.reps for n in stage.nodes]:
                above = NODES[node].parent
                if above is not None and (model, rep, above) not in seen:
                    raise MatrixError(f"stage {stage.name}: {node} needs {above} in this or an earlier stage")
        stop_at = datetime.fromisoformat(row["stop_at"].replace("Z", "+00:00"))
        return cls(row["name"], row["seed"], dict(row["families"]), models, stages, TurnLimits(**row["limits"]),
                   stop_at, sha256_hex(path.read_bytes()))

    def jobs(self) -> list[Job]:
        """All turns in collection order.

        Families are shuffled per repetition, in the same order for every model, so that a
        model that runs out of quota still covers families the others have covered. Sibling
        branches run directly after one another, in random order.
        """
        jobs: dict[str, Job] = {}
        for model in self.models:
            rank = 0
            for stage in self.stages:
                if model not in stage.models:
                    continue
                for rep in stage.reps:
                    families = sorted(self.families)
                    random.Random(f"{self.seed}:{rep}").shuffle(families)
                    for family in families:
                        order = random.Random(f"{self.seed}:{model}:{family}:{rep}:{stage.name}")
                        nodes = list(stage.nodes)
                        order.shuffle(nodes)
                        for node in sorted(nodes, key=lambda n: NODES[n].turn):  # Stable: siblings stay shuffled.
                            job = Job(model, family, rep, node, rank, stage.name)
                            if job.id not in jobs:
                                jobs[job.id] = job
                                rank += 1
        return list(jobs.values())


def run_key(matrix: Matrix, job: Job, agent: dict[str, Any], parent_checkpoint: str | None) -> str:
    """Names one attempt by everything that determines it, including the exact parent state."""
    return digest({"experiment": matrix.name, "protocol": PROTOCOL, "family": job.family,
                   "family_digest": matrix.families[job.family], "node": job.node, "rep": job.rep,
                   "agent": agent, "limits": vars(matrix.limits), "parent_checkpoint": parent_checkpoint})
