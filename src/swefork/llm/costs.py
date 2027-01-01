"""Append-only SQLite log of every API call, with a simulated list-price cost.

``list_price_usd`` is what the paid tier would have charged for the same tokens. The free
tier bills nothing, so ``billed_usd`` is a constant zero enforced by a CHECK constraint.
"""
from __future__ import annotations

import sqlite3
import threading
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from swefork.util.clock import iso
from swefork.util.jsonio import append_line

SCHEMA = """
CREATE TABLE IF NOT EXISTS api_calls (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    quota_day TEXT NOT NULL,
    model TEXT NOT NULL,
    purpose TEXT NOT NULL,
    run_key TEXT,
    http_status INTEGER NOT NULL,
    outcome TEXT NOT NULL,
    model_version TEXT,
    response_id TEXT,
    quota_ids TEXT,
    quota_limit INTEGER,
    latency_ms INTEGER NOT NULL,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    cached_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    thought_tokens INTEGER NOT NULL DEFAULT 0,
    list_price_usd REAL NOT NULL DEFAULT 0,
    billed_usd REAL NOT NULL DEFAULT 0 CHECK (billed_usd = 0)
);
CREATE INDEX IF NOT EXISTS api_calls_day ON api_calls (model, quota_day);
CREATE TRIGGER IF NOT EXISTS api_calls_no_update BEFORE UPDATE ON api_calls
BEGIN SELECT RAISE(ABORT, 'api_calls is append-only'); END;
CREATE TRIGGER IF NOT EXISTS api_calls_no_delete BEFORE DELETE ON api_calls
BEGIN SELECT RAISE(ABORT, 'api_calls is append-only'); END;
"""


@dataclass(frozen=True)
class CallRecord:
    at: str
    quota_day: str
    model: str
    purpose: str
    http_status: int
    outcome: str
    latency_ms: int
    run_key: str | None = None
    model_version: str | None = None
    response_id: str | None = None
    quota_ids: str | None = None
    quota_limit: int | None = None
    prompt_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    thought_tokens: int = 0
    list_price_usd: float = 0.0


class CostLedger:
    """``mirror`` maps a purpose to a JSON Lines file that receives a copy of its calls."""

    def __init__(self, path: Path | str, mirror: dict[str, Path] | None = None) -> None:
        self._mirror = mirror or {}
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None, timeout=30)
        self._db.row_factory = sqlite3.Row
        if path != ":memory:":
            self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(SCHEMA)

    def record(self, call: CallRecord) -> None:
        row = asdict(call)
        columns = ", ".join(row)
        marks = ", ".join(f":{name}" for name in row)
        with self._lock:
            self._db.execute(f"INSERT INTO api_calls ({columns}) VALUES ({marks})", row)
            if (copy := self._mirror.get(call.purpose)) is not None:
                append_line(copy, row)

    def requests_on(self, model: str, quota_day: str) -> int:
        """Requests that used up daily quota. Google also counts failed ones ("request still counts
        against quota"), so only refusals for quota and lost connections are left out."""
        with self._lock:
            row = self._db.execute(
                "SELECT COUNT(*) AS n FROM api_calls WHERE model = ? AND quota_day = ? AND http_status NOT IN (0, 429)",
                (model, quota_day)).fetchone()
        return int(row["n"])

    def answered_since(self, model: str, moment: datetime) -> bool:
        """Has the service answered any request for this model since then?"""
        with self._lock:
            row = self._db.execute("SELECT 1 FROM api_calls WHERE model = ? AND http_status = 200 AND at >= ? LIMIT 1",
                                   (model, iso(moment))).fetchone()
        return row is not None

    def observed_daily_limit(self, model: str) -> int | None:
        """The latest per-day limit the server reported for this model, if it ever did."""
        with self._lock:
            row = self._db.execute(
                "SELECT quota_limit FROM api_calls WHERE model = ? AND outcome = 'per_day' "
                "AND quota_limit IS NOT NULL ORDER BY id DESC LIMIT 1", (model,)).fetchone()
        return None if row is None else int(row["quota_limit"])

    def totals(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT model, COUNT(*) AS requests, SUM(http_status = 200) AS succeeded, "
                "SUM(prompt_tokens) AS prompt_tokens, SUM(cached_tokens) AS cached_tokens, "
                "SUM(output_tokens) AS output_tokens, SUM(thought_tokens) AS thought_tokens, "
                "ROUND(SUM(list_price_usd), 6) AS list_price_usd, SUM(billed_usd) AS billed_usd "
                "FROM api_calls GROUP BY model ORDER BY model").fetchall()
        return [dict(row) for row in rows]

    def summary(self) -> dict[str, Any]:
        """All calls of this project from this machine: the list price of what was free, and every quota message."""
        calls: list[dict[str, Any]] = self.rows()
        messages = [(call["model"], call["quota_ids"], call["quota_limit"]) for call in calls if call["quota_ids"]]
        limits: dict[str, dict[str, int]] = {}
        for model, quota, limit in messages:
            if limit is not None:
                what = "input_tokens" if "Tokens" in quota else "requests"
                limits.setdefault(model, {})[f"{what}_a_{'day' if 'PerDay' in quota else 'minute'}"] = limit
        models = {row.pop("model"): row for row in self.totals()}
        return {"first": calls[0]["at"] if calls else None, "last": calls[-1]["at"] if calls else None,
                "models": models,
                "total": {key: sum(row[key] for row in models.values())
                          for key in ("requests", "succeeded", "list_price_usd", "billed_usd")},
                "quota_messages_that_name_the_free_tier": {
                    "hits": sum("FreeTier" in quota for _, quota, _ in messages), "n": len(messages)},
                "limits_quoted_by_the_service": limits}

    def rows(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._db.execute("SELECT * FROM api_calls ORDER BY id").fetchall()]

    def close(self) -> None:
        with self._lock:
            self._db.close()
