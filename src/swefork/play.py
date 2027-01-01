"""Play families with an agent of your own.

This is for trying an agent out, one turn after another. The experiments of the paper run through
``runner/``, which adds a frozen plan, quotas and several workers. Turns are stored in the same
form here, so ``swefork show`` and the code in ``analysis/`` can read them.
"""
from __future__ import annotations

import importlib.util
import sys
from collections.abc import Iterator, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from swefork.agents import Agent
from swefork.analysis.analyze import fork_pairs
from swefork.analysis.outcomes import CAPABILITIES, FORK_OUTCOMES, Attempt
from swefork.checkpoints import Store
from swefork.engine import TurnEngine, TurnLimits
from swefork.families import Family
from swefork.runner.matrix import Job
from swefork.trajectory import FORKS, NODES
from swefork.util.jsonio import digest, read_json, write_json


class CannotPlay(ValueError):
    """What was asked for is not possible. The message says why."""


def load_agent(where: str, replies: int) -> Agent:
    """``where`` is ``file.py:function``. The function is told how many replies the agent has for each message."""
    file, _, function = where.rpartition(":")
    if not Path(file).is_file():
        raise CannotPlay(f"{where!r} does not name an agent; expected file.py:function")
    name = f"own_agent_{Path(file).stem}"
    spec = importlib.util.spec_from_file_location(name, file)
    if spec is None or spec.loader is None:
        raise CannotPlay(f"{file} is not a Python file")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # Dataclasses look for their module there.
    spec.loader.exec_module(module)
    make = getattr(module, function, None)
    if not callable(make):
        raise CannotPlay(f"{file} has no function {function!r}")
    return make(replies)


def play(agent: Agent, name: str, family: Family, folder: Path, limits: TurnLimits, rep: int = 1,
         turns: Sequence[str] = tuple(NODES)) -> Iterator[dict[str, Any]]:
    """Play the turns of one episode that are not stored yet, each from the saved end of the turn before it."""
    engine = TurnEngine(family, agent, Store(folder / "store"), limits)
    settings = digest([agent.describe(), asdict(limits)])
    for node in turns:
        job = Job(name, family.slug, rep, node)
        path = folder / "attempts" / f"{job.id}.json"
        if path.exists():
            stored = read_json(path)
            if digest([stored["agent"], stored["limits"]]) != settings:
                raise CannotPlay(f"{path} was played with other settings; take another name for this agent")
            continue
        before = folder / "attempts" / f"{job.parent}.json"
        if job.parent and not before.exists():
            raise CannotPlay(f"{node} starts from the end of {NODES[node].parent}, which has not been played")
        record = engine.run(node, read_json(before)["state"] if job.parent else None, f"play:{job.id}")
        record |= {"experiment": folder.name, "model": name, "rep": rep, "stage": "play", "parent_job": job.parent}
        write_json(path, record, exclusive=True)
        yield record


def summary(attempts: Sequence[Attempt]) -> str:
    """How often each capability was shown, and what each fork changed. Counts of scored turns, nothing else."""
    lines = []
    for name, (node, measure) in CAPABILITIES.items():
        scored = [a for a in attempts if a.node == node and a.scored]
        lines.append(f"{name:<12}{sum(map(measure, scored))} of {len(scored)}")
    for fork, measure in FORK_OUTCOMES.items():
        results = [(measure(a), measure(b)) for a, b in fork_pairs(attempts, fork)]
        first, second = FORKS[fork]
        lines.append(f"{fork:<12}{len(results)} pairs: {first} {sum(a for a, _ in results)}, "
                     f"{second} {sum(b for _, b in results)}, different in {sum(a != b for a, b in results)}")
    return "\n".join(lines)
