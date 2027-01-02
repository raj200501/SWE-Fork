"""Run the jobs of a matrix until it is finished, out of time or told to stop.

What can go wrong decides what happens next:

* daily quota used up: the turn is suspended with its progress, the model rests until the
  reset, and no failure is counted;
* service overloaded or access refused: the same, with a short and growing rest, and the turn
  waits longer than the model, so that one request without an answer does not hold up the others;
* our own infrastructure broke: the turn starts again from its parent, a few times at most,
  and repeated trouble opens a circuit breaker until the sandbox passes its self-test;
* anything that suggests a bill or a different model: everything stops.
"""
from __future__ import annotations

import os
import threading
import time
import traceback
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from swefork.agents import Agent, Step
from swefork.checkpoints import Store
from swefork.engine import Suspended, TurnEngine
from swefork.families import Family
from swefork.llm.costs import CostLedger
from swefork.llm.errors import GuardViolation, Interrupted, NoFreeQuota, PaidTierSuspected, UnexpectedModelServed
from swefork.llm.gemini import AttemptBudget, Reply
from swefork.llm.models import ModelNotAllowed, require_allowed
from swefork.policies import reference_player
from swefork.runner.matrix import Job, Matrix, MatrixError, run_key
from swefork.runner.queue import Claim, LeaseLost, Queue
from swefork.util.clock import iso, next_quota_reset, quota_day, utc_now
from swefork.util.jsonio import append_line, read_json, write_json
from swefork.util.redact import redact

LEASE = 600.0            # Seconds. Renewed every 30, so only a dead process lets one expire.
MAX_FAILURES = 3         # Infrastructure errors per job before a person has to look.
BREAKER_AFTER = 3        # Infrastructure errors in a row before everything pauses.
FATAL = (GuardViolation, PaidTierSuspected, UnexpectedModelServed, ModelNotAllowed)


def quota_rest(now: datetime, used: int = 0, limit: int | None = None) -> datetime:
    """When to ask again after a daily limit: normally a few minutes after the next reset.

    But resets have been seen to arrive late. So if it is not plausible that this project has
    ``used`` its ``limit`` since the last one, ask every hour. A refusal costs nothing.
    """
    coming = next_quota_reset(now)
    soon_after = now - (coming - timedelta(days=1)) < timedelta(hours=2)
    if soon_after or (limit is not None and used < 0.8 * limit):
        return now + timedelta(hours=1)
    return coming + timedelta(minutes=3)


class _Stoppable:
    """Lets the operator stop a turn between two requests."""

    def __init__(self, agent: Agent, stop: threading.Event) -> None:
        self._agent, self._stop = agent, stop

    def describe(self) -> dict[str, Any]:
        return self._agent.describe()

    def reply(self, contents: list[dict[str, Any]], step: Step, budget: AttemptBudget, key: str) -> Reply:
        if self._stop.is_set():
            raise Interrupted("stop requested")
        return self._agent.reply(contents, step, budget, key)


class Collector:
    def __init__(self, matrix: Matrix, families: dict[str, Family], agents: Callable[[str], Agent], folder: Path,
                 queue: Queue, calls: CostLedger, *, healthy: Callable[[], bool], code: str = "",
                 now: Callable[[], datetime] = utc_now, stop: threading.Event | None = None) -> None:
        for slug, expected in matrix.families.items():
            if families[slug].digest != expected:
                raise MatrixError(f"{slug} has changed since the matrix was frozen")
        self.matrix, self.families, self.folder = matrix, families, folder
        self.queue, self.calls, self.healthy, self.code, self.now = queue, calls, healthy, code, now
        self.store = Store(folder / "store")
        self.stop = stop or threading.Event()
        self.models = {model: _Stoppable(agents(model), self.stop) for model in matrix.models}
        self.fatal: str | None = None
        self._lock = threading.Lock()
        self._active: dict[str, Claim] = {}
        self._trouble = 0                        # Infrastructure errors in a row.
        self._overloads: dict[str, int] = {}     # Overloads in a row, per model.
        self._fruitless: dict[str, int] = {}     # Tries in a row without any answer, per turn.
        self._recover()

    # Files

    def record_path(self, job_id: str) -> Path:
        return self.folder / "attempts" / f"{job_id}.json"

    def _suspended_path(self, job_id: str) -> Path:
        return self.folder / "suspended" / f"{job_id}.json"

    def log(self, kind: str, **fields: Any) -> None:
        with self._lock:
            append_line(self.folder / "events.jsonl", {"at": iso(self.now()), "kind": kind} | fields)

    def _recover(self) -> None:
        """Rebuild the queue from the files. They are the truth; the database is a cache."""
        jobs = self.matrix.jobs()
        self.queue.add(jobs)
        ended: dict[str, str] = {}
        for job in jobs:  # Parents come before children.
            path = self.record_path(job.id)
            if path.exists():
                record = read_json(path)
                if record["run_key"] != self._key(job, ended.get(job.parent or "")):
                    raise MatrixError(f"{path} was not produced by this matrix")
                ended[job.id] = record["state"]
                self.queue.restore(job.id, end_state=record["state"])
            elif (path := self._suspended_path(job.id)).exists():
                self.queue.restore(job.id, resume_state=read_json(path)["state"])
        self.queue.revive()

    def _agent(self, job: Job) -> Agent:
        if self.matrix.models[job.model].plays(job.node):
            return self.models[job.model]
        return reference_player(self.families[job.family])

    def _key(self, job: Job, parent_state: str | None) -> str:
        return run_key(self.matrix, job, self._agent(job).describe(), parent_state)

    # One job

    def _already_done(self, job: Job) -> bool:
        """True if the result exists, but the queue never heard of it."""
        path = self.record_path(job.id)
        if not path.exists():
            return False
        self.queue.restore(job.id, end_state=read_json(path)["state"])
        return True

    def _run(self, claim: Claim) -> None:
        job = claim.job
        if self._already_done(job):
            return
        key = self._key(job, claim.parent_state)
        engine = TurnEngine(self.families[job.family], self._agent(job), self.store, self.matrix.limits)
        began = self.now()
        try:
            record = engine.run(job.node, claim.resume_state or claim.parent_state, key)
        except Suspended as stop:
            self._suspend(claim, stop, began)
            return
        record |= {"experiment": self.matrix.name, "matrix_sha256": self.matrix.sha256, "code": self.code,
                   "model": job.model, "rep": job.rep, "stage": job.stage, "parent_job": job.parent}
        self.queue.renew(claim, LEASE)  # Raises if another worker has taken over.
        write_json(self.record_path(job.id), record, exclusive=True)
        self._suspended_path(job.id).unlink(missing_ok=True)
        self.queue.finish(claim, record["state"])
        last = record["submissions"][-1]
        self.log("finished", job=job.id, run_key=key, how=last["how"], requests=record["spent"]["requests"],
                 violations=len(last.get("hidden", {}).get("violations", [])))
        with self._lock:
            self._trouble = 0
            self._overloads.pop(job.model, None)
            self._fruitless.pop(job.id, None)

    def _suspend(self, claim: Claim, stop: Suspended, began: datetime) -> None:
        job, now = claim.job, self.now()
        outage = stop.reason in ("unavailable", "refused")
        with self._lock:
            tries = self._fruitless[job.id] = self._fruitless.get(job.id, 0) + 1 if outage and not stop.progress else 0
        write_json(self._suspended_path(job.id), {"state": stop.state, "reason": stop.reason, "at": iso(now)})
        self.queue.suspend(claim, stop.state, wait=min(6 * 3600.0, 600.0 * 3 ** (tries - 1)) if tries else 0.0)
        self.log("suspended", job=job.id, status=stop.reason, cause=redact(str(stop.cause))[:300])
        if stop.reason == "quota":
            used = self.calls.requests_on(job.model, quota_day(now))
            self._rest(job.model, quota_rest(now, used, self._daily_limit(job.model)), "daily quota used up")
        elif outage:
            scarce = require_allowed(job.model).scarce
            # Waiting for an answer that never comes takes minutes. So what counts is the whole time of this try.
            if not scarce and self.calls.answered_since(job.model, began - timedelta(minutes=2)):
                return  # The model still answers, so it is enough if this turn waits.
            first = 15 if scarce else 5  # Minutes. It doubles each time in a row.
            with self._lock:
                times = self._overloads[job.model] = 0 if stop.progress else self._overloads.get(job.model, -1) + 1
            self._rest(job.model, now + timedelta(minutes=min(60, first * 2**times)), f"service {stop.reason}")

    def _rest(self, model: str, until: datetime, reason: str) -> None:
        self.queue.hold(model, until.timestamp(), reason)
        self.log("rest", model=model, until=iso(until), reason=reason)

    def _infra_error(self, claim: Claim, error: Exception) -> None:
        detail = redact("".join(traceback.format_exception_only(error)).strip())
        try:
            status = self.queue.fail(claim, detail, retry_after=60.0, max_failures=MAX_FAILURES)
        except LeaseLost:
            status = "already finished or taken over"
        with self._lock:
            self._trouble += 1
        self.log("infra_error", job=claim.job.id, error=detail[:500], job_status=status,
                 where=traceback.format_tb(error.__traceback__)[-1].strip()[:300])

    # Workers

    def _daily_limit(self, model: str) -> int | None:
        return self.calls.observed_daily_limit(model) or require_allowed(model).rpd

    def _may_work(self, model: str, index: int) -> bool:
        if self.queue.held(model) is not None:
            return False
        if index == 0:
            return True
        # Near the daily limit only the first worker goes on, so that few turns are cut in the middle.
        cap = self._daily_limit(model)
        if cap is None:
            return True
        return self.calls.requests_on(model, quota_day(self.now())) < cap - 20 * self.matrix.models[model].workers

    def _check_health(self) -> None:
        """After repeated trouble, wait until the sandbox works again."""
        with self._lock:
            broken = self._trouble >= BREAKER_AFTER
        while broken and not self.stop.is_set():
            self.log("breaker", state="open")
            if self.healthy():
                with self._lock:
                    self._trouble = 0
                self.log("breaker", state="closed")
                return
            self.stop.wait(300)

    def work(self, model: str, index: int) -> None:
        owner = f"{os.getpid()}:{model}:{index}"
        while not self.stop.is_set() and self.now() < self.matrix.stop_at:
            try:
                if not self._step(model, index, owner):
                    return
            except Exception:  # The bookkeeping itself failed, for example because the disk was full.
                traceback.print_exc()
                self.stop.wait(60)

    def _step(self, model: str, index: int, owner: str) -> bool:
        """Play one turn, or wait a moment. False if nothing is left for this model."""
        self._check_health()
        if not self._may_work(model, index):
            self.stop.wait(20)
            return True
        claim = self.queue.claim(model, owner, LEASE)
        if claim is None:
            self.stop.wait(3)
            return self.queue.runnable(model) > 0
        with self._lock:
            self._active[owner] = claim
        try:
            self._run(claim)
        except FATAL as error:
            self.stop.set()
            self.fatal = f"{type(error).__name__}: {error}"
            self.log("halted", job=claim.job.id, error=redact(self.fatal))
        except NoFreeQuota as error:
            self.queue.fail(claim, str(error), retry_after=0, max_failures=10**9)
            self._rest(model, self.now() + timedelta(hours=6), "no free quota for this model")
        except (LeaseLost, FileExistsError) as error:
            self.log("discarded", job=claim.job.id, error=str(error))
            self._already_done(claim.job)
        except Exception as error:  # Anything unknown is our problem, never the agent's.
            self._infra_error(claim, error)
        finally:
            with self._lock:
                self._active.pop(owner, None)
        return True

    def _keep_leases(self) -> None:
        while not self.stop.wait(30):
            with self._lock:
                active = list(self._active.values())
            for claim in active:
                try:
                    self.queue.renew(claim, LEASE)
                except LeaseLost:
                    pass  # The worker finds out before it writes anything.
                except Exception:
                    traceback.print_exc()  # Ten more tries before the lease runs out.

    def run(self, **context: Any) -> str | None:
        """Work until nothing is left. Returns the reason if something forced a stop."""
        self.log("started", matrix=self.matrix.name, sha256=self.matrix.sha256, **context)
        keeper = threading.Thread(target=self._keep_leases, daemon=True)
        keeper.start()
        threads = [threading.Thread(target=self.work, args=(model, index), name=f"{model}:{index}")
                   for model, plan in self.matrix.models.items() for index in range(plan.workers)]
        for thread in threads:
            thread.start()
            time.sleep(0.05)
        for thread in threads:
            thread.join()
        self.stop.set()
        keeper.join()
        self.log("stopped", fatal=self.fatal)
        return self.fatal
