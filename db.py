from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from core import CheckResult


DB_PATH = Path(__file__).parent / "checker.db"


SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL,
  source_base TEXT NOT NULL,
  target_base TEXT NOT NULL,
  status TEXT NOT NULL,
  total INTEGER,
  passed INTEGER,
  failed INTEGER,
  error_message TEXT
);

CREATE TABLE IF NOT EXISTS results (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  source_url TEXT NOT NULL,
  target_url TEXT NOT NULL,
  final_url TEXT,
  status_code INTEGER,
  result TEXT NOT NULL,
  reason TEXT,
  elapsed_ms INTEGER
);

CREATE INDEX IF NOT EXISTS idx_results_run ON results(run_id);
"""


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(SCHEMA)


def create_run(source_base: str, target_base: str) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO runs (created_at, source_base, target_base, status) "
            "VALUES (?, ?, ?, 'pending')",
            (datetime.now().isoformat(timespec="seconds"), source_base, target_base),
        )
        return cur.lastrowid


def mark_running(run_id: int) -> None:
    with _connect() as conn:
        conn.execute("UPDATE runs SET status = 'running' WHERE id = ?", (run_id,))


def mark_done(run_id: int, total: int, passed: int, failed: int) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE runs SET status = 'done', total = ?, passed = ?, failed = ? "
            "WHERE id = ?",
            (total, passed, failed, run_id),
        )


def mark_error(run_id: int, message: str) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE runs SET status = 'error', error_message = ? WHERE id = ?",
            (message, run_id),
        )


def save_results(run_id: int, results: list[CheckResult]) -> None:
    rows = [
        (
            run_id,
            r.source_url,
            r.target_url,
            r.final_url,
            r.status_code,
            r.result,
            r.reason,
            r.elapsed_ms,
        )
        for r in results
    ]
    with _connect() as conn:
        conn.executemany(
            "INSERT INTO results (run_id, source_url, target_url, final_url, "
            "status_code, result, reason, elapsed_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )


def get_run(run_id: int) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return dict(row) if row else None


def get_results(run_id: int) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM results WHERE run_id = ? "
            "ORDER BY (result = 'PASS'), source_url",
            (run_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def list_runs(limit: int = 50) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


def delete_run(run_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM results WHERE run_id = ?", (run_id,))
        conn.execute("DELETE FROM runs WHERE id = ?", (run_id,))
