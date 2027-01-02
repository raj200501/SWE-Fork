"""The persistent container an agent works in.

Two unprivileged users share the container. The keeper process runs as ``nobody`` and
every agent command runs as UID 1000, so the agent cannot stop its own sandbox: with a
single user, one ``kill -9 -1`` would end the container and lose the whole workspace.

State lives in size-limited tmpfs mounts. Nothing from the host is mounted, and the
environment contains no credentials, no benchmark name and no hint of a hidden test.
"""
from __future__ import annotations

import contextlib
import io
import json
import uuid
from dataclasses import dataclass
from typing import Any

from swefork.sandbox.docker import AGENT_IMAGE, HARDENING, InfraError, Output, docker, ensure_image, must
from swefork.sandbox.tree import Limits, Tree, WorkspaceRejected

ROOTS = {"/workspace": "workspace", "/home/agent": "home", "/tmp": "tmp"}
KEEPER_USER = "65534:65534"
AGENT_USER = "1000:1000"
SETUP_TIMEOUT = 60.0
# How Docker answers, with exit code 1 like many a command, if the container has ended or is gone.
_LOST = (b"Error response from daemon", b"Error: No such container")


@dataclass(frozen=True)
class BoxLimits:
    memory: str = "768m"
    cpus: str = "1.5"
    pids: int = 192
    workspace_mb: int = 64
    tmp_mb: int = 32
    home_mb: int = 16
    command_seconds: int = 60
    max_command_seconds: int = 120
    output_bytes: int = 12_000       # What the agent sees per stream.
    output_hard_cap: int = 8 << 20   # Beyond this the command is stopped.


# Runs inside the container as the agent user. Reads one JSON request from stdin.
_FILE_HELPER = r"""
import json, os, sys
req = json.load(sys.stdin)
path = os.path.join("/workspace", req["path"])
def done(**kw):
    sys.stdout.write(json.dumps(kw)); sys.exit(0)
def load():
    if os.path.isdir(path): done(error="Is a directory: " + req["path"])
    if os.path.getsize(path) > 2_000_000: done(error="File is too large to open with this tool")
    with open(path, encoding="utf-8", newline="") as fh: return fh.read()
def store(text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh: fh.write(text)
try:
    if req["op"] == "read":
        lines = load().splitlines(keepends=True)
        start = max(int(req.get("start_line") or 1), 1)
        stop = min(int(req.get("end_line") or len(lines)), len(lines))
        done(text="".join(lines[start - 1:stop]), start=start, end=stop, total=len(lines))
    elif req["op"] == "write":
        existed = os.path.exists(path)
        store(req["content"])
        done(created=not existed, bytes=len(req["content"].encode()))
    elif req["op"] == "edit":
        text, old = load(), req["old"]
        count = text.count(old) if old else 0
        if count == 0: done(error="old_text was not found in the file")
        if count > 1 and not req.get("all"):
            done(error=f"old_text occurs {count} times; make it unique or set replace_all")
        store(text.replace(old, req["new"]))
        done(replaced=count)
except UnicodeDecodeError: done(error="Not a UTF-8 text file: " + req["path"])
except OSError as e: done(error=f"{e.strerror}: {req['path']}")
"""

# Ends all processes of the agent and waits until they are gone. The keeper belongs to another user and stays.
_QUIESCE = r"""
import os, signal, subprocess, time
def others():
    for name in set(os.listdir("/proc")) - {str(os.getpid())}:
        try:
            if name.isdigit() and os.stat("/proc/" + name).st_uid == os.getuid(): return True
        except OSError: pass
end = time.monotonic() + 20
while others():
    if time.monotonic() > end: raise SystemExit("some processes do not end")
    os.kill(-1, signal.SIGKILL)
    time.sleep(0.02)
subprocess.run(["chmod", "-R", "u+rwX", "/workspace", "/home/agent", "/tmp"], stderr=subprocess.DEVNULL)
"""


class AgentBox:
    """Create with a tree whose top-level names are ``workspace``, ``home`` and ``tmp``."""

    def __init__(self, tree: Tree, limits: BoxLimits | None = None) -> None:
        self.limits = limits or BoxLimits()
        self.name = f"swefork-agent-{uuid.uuid4().hex[:16]}"
        self._open = False
        ensure_image(AGENT_IMAGE)
        size = self.limits
        mounts: list[str] = []
        for path, mb, mode in (("/workspace", size.workspace_mb, "0755"), ("/home/agent", size.home_mb, "0755"),
                               ("/tmp", size.tmp_mb, "1777")):
            mounts += ["--tmpfs", f"{path}:rw,nosuid,nodev,size={mb}m,uid=1000,gid=1000,mode={mode}"]
        must(docker("run", "-d", "--name", self.name, "--hostname", "dev", *HARDENING, "--user", KEEPER_USER,
                    "--pids-limit", str(size.pids), "--memory", size.memory, "--memory-swap", size.memory,
                    "--cpus", size.cpus, *mounts, AGENT_IMAGE, "sleep", "infinity", timeout=SETUP_TIMEOUT),
             "starting the agent container")
        self._open = True
        try:
            for path, arc in ROOTS.items():
                part = tree.under(arc)
                if len(part):
                    must(self._exec(["tar", "-xpf", "-", "-C", path], stdin=part.to_tar(), timeout=SETUP_TIMEOUT),
                         f"loading {path}")
        except BaseException:
            self.close()
            raise

    def __enter__(self) -> AgentBox:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _exec(self, command: list[str], *, stdin: bytes | None = None, timeout: float,
              keep: int = 1 << 20, hard_cap: int = 64 << 20) -> Output:
        if not self._open:
            raise InfraError("the agent container is closed")
        interactive = ["-i"] if stdin is not None else []
        return docker("exec", *interactive, "--user", AGENT_USER, "--workdir", "/workspace",
                      "--env", "HOME=/home/agent", "--env", "LANG=C.UTF-8", "--env", "TERM=dumb",
                      self.name, *command, stdin=stdin, timeout=timeout, keep=keep, hard_cap=hard_cap)

    def _require_alive(self) -> None:
        state = docker("inspect", "-f", "{{.State.Running}}", self.name, timeout=20)
        if state.stdout.strip() != b"true":
            raise InfraError(f"agent container {self.name} is gone")

    def bash(self, command: str, seconds: int | None = None) -> Output:
        """Run one shell command with a time limit that also covers its child processes."""
        limit = max(1, min(seconds or self.limits.command_seconds, self.limits.max_command_seconds))
        output = self._exec(["timeout", "--kill-after=2", str(limit), "bash", "-c", command],
                            timeout=limit + 15, keep=self.limits.output_bytes, hard_cap=self.limits.output_hard_cap)
        if output.overflowed or output.timed_out:
            self.quiesce()  # The client is gone but the process may still be running.
        if output.exit_code not in (0, 1) or output.stderr.startswith(_LOST):
            self._require_alive()
        timed_out = output.timed_out or (output.exit_code in (124, 137) and output.seconds >= limit)
        return Output(output.exit_code, output.stdout, output.stderr, output.stdout_bytes, output.stderr_bytes,
                      timed_out, output.overflowed, output.seconds)

    def python(self, source: str, stdin: bytes = b"", seconds: int = 60) -> bytes:
        """Run our own script as the agent user. For audits, never for agent commands."""
        return must(self._exec(["python", "-I", "-c", source], stdin=stdin, timeout=seconds), "audit script").stdout

    def file(self, **request: Any) -> dict[str, Any]:
        """Run one file operation inside the container, so that it has only the agent's rights."""
        output = self._exec(["python", "-I", "-c", _FILE_HELPER], stdin=json.dumps(request).encode(), timeout=30,
                            keep=6 << 20, hard_cap=12 << 20)
        if output.exit_code == 0 and not output.overflowed:
            with contextlib.suppress(ValueError):
                return json.loads(output.stdout)
        self._require_alive()
        detail = output.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or ["no output"]
        return {"error": f"the file operation failed: {detail[0][:200]}"}

    def quiesce(self) -> None:
        """Stop every process the agent left running and make its files readable."""
        command = ["python", "-I", "-c", _QUIESCE]
        for _ in range(3):
            if self._exec(command, timeout=SETUP_TIMEOUT).exit_code == 0:
                return self._require_alive()
            # A fork bomb can take every process that the container may have, so that ours does not get to run.
            # A second container that sees the same processes has a limit of its own.
            docker("run", "--rm", "--pid", f"container:{self.name}", *HARDENING, "--init=false", "--user", AGENT_USER,
                   AGENT_IMAGE, *command, timeout=SETUP_TIMEOUT)
        raise InfraError(f"the processes in {self.name} do not end")

    def snapshot(self, limits: Limits | None = None) -> Tree:
        """Stop background work, then capture workspace, home and tmp as one tree."""
        self.quiesce()
        limits = limits or Limits()
        transform = ["--transform", "s,^home/agent,home,S"]  # Flag S leaves symlink targets alone.
        output = self._exec(["tar", "-cf", "-", "-C", "/", *transform, "workspace", "home/agent", "tmp"],
                            timeout=SETUP_TIMEOUT, keep=(limits.max_total_bytes + (8 << 20)) * 2,
                            hard_cap=limits.max_total_bytes + (8 << 20))
        if output.overflowed:
            raise WorkspaceRejected(f"workspace exceeds {limits.max_total_bytes} bytes")
        # Exit code 1 means that a file changed while it was read, which cannot happen after quiesce.
        must(output, "reading the workspace")
        return Tree.from_tar(io.BytesIO(output.stdout), limits, ROOTS)

    def close(self) -> None:
        if self._open:
            self._open = False
            docker("rm", "-f", self.name, timeout=60)
