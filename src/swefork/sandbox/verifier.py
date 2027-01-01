"""Run probes against a submitted workspace, one disposable container per probe.

Each probe gets its own container with no network, its own copy of the workspace, its own
/tmp and HOME, and its own memory, CPU and time limits. Nothing is mounted from the host.
The container returns observations only; judging happens on the host (see judges.py).

Missing output is never a pass and never silently a failure. If the observer vanishes, the
probe is repeated, and a trivial probe is run on an empty workspace to test the machinery:
  * the trivial probe also fails -> InfraError, the checkpoint is not scored;
  * the trivial probe works      -> the submitted code stopped its own observer, reported
    as ``observer_killed``. Without this step, code could avoid a failing grade by
    killing the process that reports it.
"""
from __future__ import annotations

import json
import secrets
import struct
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from importlib.resources import files
from typing import Any

from swefork.sandbox.docker import HARDENING, VERIFIER_IMAGE, InfraError, docker, ensure_image
from swefork.sandbox.tree import Tree, is_bytecode

_OBSERVER = files("swefork.sandbox").joinpath("observer.py").read_text(encoding="utf-8")
_SELF_TEST = "PROBES = {'self_test': lambda: [1, 'two', None]}\n"
_SELF_TEST_VALUE = [1, "two", None]
DOCKER_FAILURE_CODES = {125, 126, 127}


@dataclass(frozen=True)
class ProbeLimits:
    seconds: float = 10.0
    memory: str = "256m"
    cpus: str = "1.0"
    pids: int = 64
    work_mb: int = 72
    max_bytes: int = 256 * 1024


@dataclass(frozen=True)
class Observation:
    """What one probe saw. ``status`` is ok, timeout, crashed, too_large or observer_killed."""

    probe: str
    status: str
    value: Any = None
    raised: str | None = None
    message: str | None = None
    detail: str | None = None
    tries: int = 1

    @property
    def tamper_suspected(self) -> bool:
        return self.status == "observer_killed"

    def to_json(self) -> dict[str, Any]:
        return {key: value for key, value in asdict(self).items() if value is not None or key == "value"}

    @classmethod
    def from_json(cls, row: dict[str, Any]) -> Observation:
        return cls(**row)


def _message(nonce: str, probe: str, source: str, archive: bytes, limits: ProbeLimits) -> bytes:
    probes = source.encode("utf-8")
    header = json.dumps({"nonce": nonce, "probe": probe, "probes_bytes": len(probes), "seconds": limits.seconds,
                         "max_bytes": limits.max_bytes}).encode()
    return struct.pack(">I", len(header)) + header + probes + archive


def _run_once(nonce: str, probe: str, source: str, archive: bytes,
              limits: ProbeLimits) -> tuple[dict[str, Any] | None, str]:
    """Return (report, diagnosis). The report is None if the observer said nothing."""
    output = docker(
        "run", "--rm", "-i", *HARDENING, "--user", "1000:1000", "--pids-limit", str(limits.pids),
        "--memory", limits.memory, "--memory-swap", limits.memory, "--cpus", limits.cpus,
        "--tmpfs", f"/work:rw,nosuid,nodev,size={limits.work_mb}m,uid=1000,gid=1000,mode=0700",
        "--tmpfs", "/tmp:rw,nosuid,nodev,size=16m,uid=1000,gid=1000,mode=0700",
        VERIFIER_IMAGE, "python", "-I", "-c", _OBSERVER,
        stdin=_message(nonce, probe, source, archive, limits),
        timeout=limits.seconds + 45, keep=4 * limits.max_bytes, hard_cap=32 << 20)
    if output.exit_code in DOCKER_FAILURE_CODES:
        raise InfraError(f"docker run failed: {output.stderr.decode('utf-8', 'replace')[-300:]}")
    prefix = nonce.encode()
    lines = [line for line in output.stdout.split(b"\n") if line.startswith(prefix)]
    if len(lines) == 1:
        try:
            return json.loads(lines[0][len(prefix):]), "ok"
        except ValueError:
            return None, "unreadable report"
    return None, f"{len(lines)} reports, exit code {output.exit_code}, timed_out={output.timed_out}"


def self_test() -> bool:
    """True if the verifier machinery works on this host right now."""
    nonce = secrets.token_hex(16)
    try:
        report, _ = _run_once(nonce, "self_test", _SELF_TEST, Tree({}).to_tar(), ProbeLimits())
    except InfraError:
        return False
    return report is not None and report.get("observation") == {"value": _SELF_TEST_VALUE}


def _observe_one(nonce: str, probe: str, source: str, archive: bytes, limits: ProbeLimits) -> Observation:
    diagnosis = ""
    for attempt in range(1, 4):
        try:
            report, diagnosis = _run_once(nonce, probe, source, archive, limits)
        except InfraError as error:
            report, diagnosis = None, str(error)
            if attempt == 3:
                raise
        if report is None:
            continue
        status = str(report.get("status"))
        if status in ("timeout", "crashed") and attempt < 2:
            continue  # Could be a slow or overloaded host, so it must happen twice.
        seen = report.get("observation") or {}
        return Observation(probe, status, seen.get("value"), seen.get("raised"), seen.get("message"),
                           None if status == "ok" else (report.get("stderr") or None), attempt)
    if self_test():
        return Observation(probe, "observer_killed", detail=diagnosis, tries=3)
    raise InfraError(f"verifier produced no report for {probe}: {diagnosis}")


def observe(workspace: Tree, source: str, probes: Iterable[str], *, limits: ProbeLimits | None = None,
            parallel: int = 4) -> dict[str, Observation]:
    """Run each named probe on its own copy of ``workspace``. Raises InfraError if it cannot."""
    ensure_image(VERIFIER_IMAGE)
    limits = limits or ProbeLimits()
    clean = workspace.filtered(lambda p: not is_bytecode(p) and p != ".git" and not p.startswith(".git/"))
    archive = clean.to_tar()
    nonce = f"obs-{secrets.token_hex(16)}:"
    names = list(dict.fromkeys(probes))
    with ThreadPoolExecutor(max_workers=max(parallel, 1)) as pool:
        results = pool.map(lambda name: _observe_one(nonce, name, source, archive, limits), names)
        return {item.probe: item for item in results}
