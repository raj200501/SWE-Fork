"""Thin wrapper around the Docker CLI with output capped while it streams."""
from __future__ import annotations

import contextlib
import functools
import hashlib
import os
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import IO

# Pinned by digest, so that every run uses the same interpreter and tools.
BASE_IMAGES = {
    "agent": "python@sha256:6a5147c10864953ec4f0bfb231392018cf6eef451f6226a1355f8009864d4a31",     # 3.12
    "verifier": "python@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76",  # 3.12-slim
}
# The official images ship without bytecode. On a read-only root every start of Python would
# compile the standard library again, which made one probe four times slower.
_DOCKERFILE = """FROM {base}
RUN python -m compileall -q -j 0 --invalidation-mode unchecked-hash /usr/local/lib/python3.12 || true
"""


def _tag(role: str) -> str:
    recipe = _DOCKERFILE.format(base=BASE_IMAGES[role])
    return f"swefork-{role}:{hashlib.sha256(recipe.encode()).hexdigest()[:16]}"


AGENT_IMAGE, VERIFIER_IMAGE = _tag("agent"), _tag("verifier")
LABEL = "swefork"

# The same restrictions apply to every container we start.
HARDENING = ("--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
             "--init", "--ipc", "none", "--label", f"{LABEL}={os.getpid()}")


class InfraError(RuntimeError):
    """Docker or the host failed. Never counted against an agent."""


@dataclass(frozen=True)
class Output:
    exit_code: int | None  # None if the process was killed by us.
    stdout: bytes
    stderr: bytes
    stdout_bytes: int  # Total produced, including what was cut.
    stderr_bytes: int
    timed_out: bool
    overflowed: bool
    seconds: float


class _Collector(threading.Thread):
    """Reads a pipe to its end but keeps only the first and last parts in memory."""

    def __init__(self, stream: IO[bytes], keep: int, hard_cap: int, on_overflow: threading.Event) -> None:
        super().__init__(daemon=True)
        self._stream, self._half, self._hard_cap = stream, max(keep // 2, 1), hard_cap
        self._overflow = on_overflow
        self._head, self._tail = bytearray(), bytearray()
        self.total = 0

    def run(self) -> None:
        with contextlib.suppress(ValueError, OSError):  # The pipe closes when we kill the process.
            while chunk := self._stream.read1(65536):  # type: ignore[attr-defined]
                self.total += len(chunk)
                room = self._half - len(self._head)
                if room > 0:
                    self._head += chunk[:room]
                    chunk = chunk[room:]
                self._tail += chunk
                if len(self._tail) > self._half:
                    del self._tail[:-self._half]
                if self.total > self._hard_cap:
                    self._overflow.set()
                    return

    def value(self) -> bytes:
        cut = self.total - len(self._head) - len(self._tail)
        marker = f"\n... [{cut} bytes omitted] ...\n".encode() if cut > 0 else b""
        return bytes(self._head) + marker + bytes(self._tail)


def run(argv: list[str], *, stdin: bytes | None = None, timeout: float, keep: int = 1 << 20,
        hard_cap: int = 64 << 20) -> Output:
    """Run a command, holding at most ``keep`` bytes per stream however much it prints."""
    started = time.monotonic()
    try:
        process = subprocess.Popen(argv, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as error:
        raise InfraError(f"cannot start {argv[0]}: {error}") from None
    overflow = threading.Event()
    out = _Collector(process.stdout, keep, hard_cap, overflow)  # type: ignore[arg-type]
    err = _Collector(process.stderr, keep, hard_cap, overflow)  # type: ignore[arg-type]
    out.start()
    err.start()

    def feed() -> None:
        with contextlib.suppress(BrokenPipeError, OSError, ValueError):
            process.stdin.write(stdin)  # type: ignore[union-attr,arg-type]
            process.stdin.close()  # type: ignore[union-attr]

    if stdin is not None:
        threading.Thread(target=feed, daemon=True).start()
    timed_out = False
    deadline = started + timeout
    while process.poll() is None:
        if overflow.is_set():
            break
        if time.monotonic() > deadline:
            timed_out = True
            break
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.wait(0.02 if time.monotonic() - started < 2 else 0.2)
    code = process.poll()
    if code is None:
        process.kill()
        process.wait()
    out.join(5)
    err.join(5)
    return Output(code, out.value(), err.value(), out.total, err.total, timed_out, overflow.is_set(),
                  time.monotonic() - started)


def docker(*args: str, stdin: bytes | None = None, timeout: float = 60.0, keep: int = 1 << 20,
           hard_cap: int = 64 << 20) -> Output:
    return run(["docker", *args], stdin=stdin, timeout=timeout, keep=keep, hard_cap=hard_cap)


def must(output: Output, what: str) -> Output:
    if output.exit_code != 0:
        detail = output.stderr.decode("utf-8", "replace").strip()[-400:]
        raise InfraError(f"{what} failed (exit {output.exit_code}, timed_out={output.timed_out}): {detail}")
    return output


@functools.cache
def ensure_image(image: str) -> None:
    """Build one of our two images if this machine does not have it yet."""
    if docker("image", "inspect", image, timeout=20).exit_code == 0:
        return
    role = next(name for name in BASE_IMAGES if image == _tag(name))
    base = BASE_IMAGES[role]
    if docker("image", "inspect", base, timeout=20).exit_code != 0:
        must(docker("pull", "-q", base, timeout=900), f"pulling {base}")
    recipe = _DOCKERFILE.format(base=base).encode()
    must(docker("build", "-q", "--network", "none", "-t", image, "-", stdin=recipe, timeout=900),
         f"building {image}")


def _is_running(pid: str) -> bool:
    """A process that has ended can stay in the list for some seconds, until another one takes note of it."""
    try:
        return Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[0] != "Z"
    except OSError:
        return False


def remove_leftovers() -> int:
    """Remove containers whose owner process no longer exists. Other live runs keep theirs."""
    listed = must(docker("ps", "-a", "--filter", f"label={LABEL}", "--format", f'{{{{.ID}}}} {{{{.Label "{LABEL}"}}}}'),
                  "listing containers").stdout.decode().split("\n")
    orphans = [name for name, _, owner in (line.partition(" ") for line in listed)
               if name and not (owner.isdigit() and _is_running(owner))]
    if orphans:
        docker("rm", "-f", *orphans)
    return len(orphans)
