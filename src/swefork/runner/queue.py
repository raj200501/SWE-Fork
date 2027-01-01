"""SQLite job queue with atomic claims and expiring leases.

The queue only decides what to run next. Results live in immutable files, and the queue
can be rebuilt from them at any time.
"""
from __future__ import annotations

import sqlite3
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from swefork.runner.matrix import Job

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    model TEXT NOT NULL, family TEXT NOT NULL, rep INTEGER NOT NULL, node TEXT NOT NULL,
    parent TEXT REFERENCES jobs (id), rank INTEGER NOT NULL, stage TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('blocked', 'ready', 'running', 'done', 'dead')),
    owner TEXT, lease_until REAL,
    not_before REAL NOT NULL DEFAULT 0,
    failures INTEGER NOT NULL DEFAULT 0,  -- Infrastructure errors only; quota stops never count.
    resume_state TEXT,                    -- Stored state of a suspended turn.
    end_state TEXT,                       -- Stored state after the turn; children start from it.
    error TEXT
);
CREATE INDEX IF NOT EXISTS jobs_next ON jobs (model, status, rank);
CREATE TABLE IF NOT EXISTS holds (model TEXT PRIMARY KEY, until REAL NOT NULL, reason TEXT NOT NULL);
"""


@dataclass(frozen=True)
class Claim:
    job: Job
    owner: str
    parent_state: str | None
    resume_state: str | None


class LeaseLost(RuntimeError):
    """Another worker took over the job, so this result must not be used."""


class Queue:
    def __init__(self, path: Path | str, clock: Callable[[], float] = time.time) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None, timeout=30)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)

    def _write(self, action: Callable[[], object]) -> object:
        """Run ``action`` in one immediate transaction: also safe with several processes."""
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                result = action()
                self._db.execute("COMMIT")
                return result
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

    def add(self, jobs: Iterable[Job]) -> None:
        rows = [(j.id, j.model, j.family, j.rep, j.node, j.parent, j.rank, j.stage,
                 "blocked" if j.parent else "ready") for j in jobs]
        self._write(lambda: self._db.executemany(
            "INSERT OR IGNORE INTO jobs (id, model, family, rep, node, parent, rank, stage, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", rows))

    def claim(self, model: str, owner: str, lease: float) -> Claim | None:
        """Take the first job in order that can run now. Jobs with an expired lease count as free."""
        def take() -> Claim | None:
            now = self._clock()
            row = self._db.execute(
                "SELECT * FROM jobs WHERE model = ? AND not_before <= ? AND (status = 'ready' OR "
                "(status = 'running' AND lease_until < ?)) ORDER BY rank LIMIT 1", (model, now, now)).fetchone()
            if row is None:
                return None
            self._db.execute("UPDATE jobs SET status = 'running', owner = ?, lease_until = ? WHERE id = ?",
                             (owner, now + lease, row["id"]))
            above = self._db.execute("SELECT end_state FROM jobs WHERE id = ?", (row["parent"],)).fetchone()
            job = Job(row["model"], row["family"], row["rep"], row["node"], row["rank"], row["stage"])
            return Claim(job, owner, above["end_state"] if above else None, row["resume_state"])
        return self._write(take)  # type: ignore[return-value]

    def _own(self, claim: Claim, change: str, values: tuple[object, ...]) -> None:
        """Change a job, but only while this claim still holds it."""
        cursor = self._db.execute(f"UPDATE jobs SET {change} WHERE id = ? AND status = 'running' AND owner = ?",
                                  (*values, claim.job.id, claim.owner))
        if cursor.rowcount != 1:
            raise LeaseLost(claim.job.id)

    def renew(self, claim: Claim, lease: float) -> None:
        self._write(lambda: self._own(claim, "lease_until = ?", (self._clock() + lease,)))

    def finish(self, claim: Claim, end_state: str) -> None:
        def done() -> None:
            self._own(claim, "status = 'done', end_state = ?, resume_state = NULL, owner = NULL", (end_state,))
            self._unblock(claim.job.id)
        self._write(done)

    def _unblock(self, job_id: str) -> None:
        self._db.execute("UPDATE jobs SET status = 'ready' WHERE parent = ? AND status = 'blocked'", (job_id,))

    def restore(self, job_id: str, *, end_state: str | None = None, resume_state: str | None = None) -> None:
        """Bring the queue up to date with a result or a suspended turn found on disk."""
        def update() -> None:
            if end_state is not None:
                self._db.execute("UPDATE jobs SET status = 'done', end_state = ?, resume_state = NULL, owner = NULL "
                                 "WHERE id = ?", (end_state, job_id))
                self._unblock(job_id)
            elif resume_state is not None:
                self._db.execute("UPDATE jobs SET resume_state = ? WHERE id = ? AND status != 'done'",
                                 (resume_state, job_id))
        self._write(update)

    def suspend(self, claim: Claim, resume_state: str, wait: float = 0.0) -> None:
        """Put a turn back that stopped for a reason outside the agent. It keeps its progress.

        ``wait`` seconds have to pass before it is its turn again, so that others can go first.
        """
        self._write(lambda: self._own(claim, "status = 'ready', owner = NULL, resume_state = ?, not_before = ?",
                                      (resume_state, self._clock() + wait)))

    def revive(self) -> int:
        """Give turns that were given up another chance. Someone may have repaired what was broken."""
        return self._write(lambda: self._db.execute(  # type: ignore[return-value]
            "UPDATE jobs SET status = 'ready', failures = 0, not_before = 0 WHERE status = 'dead'").rowcount)

    def unfinished(self) -> int:
        with self._lock:
            return int(self._db.execute("SELECT COUNT(*) FROM jobs WHERE status != 'done'").fetchone()[0])

    def fail(self, claim: Claim, error: str, *, retry_after: float, max_failures: int) -> str:
        """Record an infrastructure error. Returns the new status, 'ready' or 'dead'."""
        def record() -> str:
            row = self._db.execute("SELECT failures FROM jobs WHERE id = ?", (claim.job.id,)).fetchone()
            failures = row["failures"] + 1
            status = "dead" if failures >= max_failures else "ready"
            self._own(claim, "status = ?, owner = NULL, failures = ?, error = ?, not_before = ?",
                      (status, failures, error[:2000], self._clock() + retry_after))
            return status
        return self._write(record)  # type: ignore[return-value]

    def hold(self, model: str, until: float, reason: str) -> None:
        self._write(lambda: self._db.execute("INSERT OR REPLACE INTO holds VALUES (?, ?, ?)", (model, until, reason)))

    def held(self, model: str) -> tuple[float, str] | None:
        with self._lock:
            row = self._db.execute("SELECT until, reason FROM holds WHERE model = ? AND until > ?",
                                   (model, self._clock())).fetchone()
        return None if row is None else (row["until"], row["reason"])

    def runnable(self, model: str) -> int:
        """Jobs that are running or can still run without anyone repairing something."""
        with self._lock:
            return int(self._db.execute("SELECT COUNT(*) FROM jobs WHERE model = ? AND status IN ('ready', 'running')",
                                        (model,)).fetchone()[0])

    def rows(self) -> list[dict[str, object]]:
        with self._lock:
            return [dict(row) for row in self._db.execute("SELECT * FROM jobs ORDER BY model, rank")]
