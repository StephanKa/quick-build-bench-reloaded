from __future__ import annotations

import json
import secrets
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any


@contextmanager
def connect(path: str) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db(path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY,
                share_token TEXT UNIQUE,
                kind TEXT NOT NULL CHECK(kind IN ('quick', 'build')),
                code TEXT NOT NULL,
                options_json TEXT NOT NULL,
                result_json TEXT NOT NULL,
                stdout TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            );
            CREATE INDEX IF NOT EXISTS runs_created ON runs(created_at DESC);
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                result_json TEXT,
                error TEXT,
                progress TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            );
            CREATE INDEX IF NOT EXISTS jobs_created ON jobs(created_at DESC);
            CREATE TABLE IF NOT EXISTS rate_limits (
                client_key TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS rate_limits_created ON rate_limits(created_at);
            """)
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(runs)")}
        if "share_token" not in columns:
            try:
                connection.execute("ALTER TABLE runs ADD COLUMN share_token TEXT")
            except sqlite3.OperationalError as exc:
                if "duplicate column name" not in str(exc).lower():
                    raise
        connection.execute("CREATE UNIQUE INDEX IF NOT EXISTS runs_share_token ON runs(share_token)")
        connection.execute("UPDATE runs SET share_token = lower(hex(randomblob(24))) WHERE share_token IS NULL")


def save_run(
    path: str,
    run_id: str,
    kind: str,
    code: str,
    options: dict[str, Any],
    result: dict[str, Any],
    stdout: str,
) -> None:
    with connect(path) as connection:
        connection.execute(
            """
            INSERT OR REPLACE INTO runs
                (id, share_token, kind, code, options_json, result_json, stdout)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                secrets.token_urlsafe(24),
                kind,
                code,
                json.dumps(options),
                json.dumps(result),
                stdout[-100_000:],
            ),
        )


def get_run(path: str, run_id: str) -> dict[str, Any] | None:
    with connect(path) as connection:
        row = connection.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        return None
    return {
        "id": row["id"],
        "kind": row["kind"],
        "code": row["code"],
        "options": json.loads(row["options_json"]),
        "result": json.loads(row["result_json"]),
        "stdout": row["stdout"],
        "created_at": row["created_at"],
        "share_token": row["share_token"],
    }


def public_result(result: dict[str, Any]) -> dict[str, Any]:
    result.pop("stdout", None)
    result.pop("assembly", None)
    result.pop("perf_annotation", None)
    result.pop("perf_disassembly", None)
    for compiler_result in result.get("compilers", []):
        compiler_result.pop("stdout", None)
        compiler_result.pop("time_trace", None)
    return result


def list_runs(path: str, kind: str, limit: int = 20) -> list[dict[str, Any]]:
    query = "SELECT id, kind, options_json, result_json, created_at FROM runs "
    query += "WHERE kind = ? ORDER BY created_at DESC LIMIT ?"
    with connect(path) as connection:
        rows = connection.execute(
            query,
            (kind, min(max(limit, 1), 100)),
        ).fetchall()
    runs = []
    for row in rows:
        result = public_result(json.loads(row["result_json"]))
        runs.append(
            {
                "id": row["id"],
                "kind": row["kind"],
                "options": json.loads(row["options_json"]),
                "result": result,
                "created_at": row["created_at"],
            }
        )
    return runs


def get_shared_run(path: str, share_token: str) -> dict[str, Any] | None:
    with connect(path) as connection:
        row = connection.execute("SELECT id FROM runs WHERE share_token = ?", (share_token,)).fetchone()
    return get_run(path, row["id"]) if row else None


def save_job(path: str, job_id: str, status: str) -> None:
    with connect(path) as connection:
        connection.execute("INSERT INTO jobs (id, status) VALUES (?, ?)", (job_id, status))
        connection.execute("DELETE FROM jobs WHERE id IN (SELECT id FROM jobs ORDER BY created_at DESC, rowid DESC LIMIT -1 OFFSET 500)")


def update_job(
    path: str,
    job_id: str,
    status: str,
    result: dict[str, Any] | None = None,
    error: str | None = None,
    progress: str | None = None,
) -> None:
    with connect(path) as connection:
        connection.execute(
            """
            UPDATE jobs
            SET status = ?, result_json = ?, error = ?,
                progress = COALESCE(?, progress),
                updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
            WHERE id = ?
            """,
            (status, json.dumps(result) if result is not None else None, error, progress, job_id),
        )


def get_job(path: str, job_id: str) -> dict[str, Any] | None:
    with connect(path) as connection:
        row = connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None:
        return None
    result = {"id": row["id"], "status": row["status"]}
    if row["result_json"] is not None:
        result["result"] = json.loads(row["result_json"])
    if row["error"] is not None:
        result["error"] = row["error"]
    if row["progress"]:
        result["progress"] = row["progress"]
    return result


def recover_jobs(path: str, stale_after_seconds: int = 3600) -> None:
    with connect(path) as connection:
        connection.execute(
            """
            UPDATE jobs
            SET status = 'error', error = 'Application restarted before this job completed',
                updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
            WHERE status IN ('queued', 'running')
              AND updated_at < strftime('%Y-%m-%dT%H:%M:%fZ', 'now', ?)
            """,
            (f"-{max(1, stale_after_seconds)} seconds",),
        )


def consume_rate_limit(path: str, client_key: str, limit: int, window_seconds: int) -> bool:
    now = time.time()
    cutoff = now - window_seconds
    with connect(path) as connection:
        connection.execute("DELETE FROM rate_limits WHERE created_at <= ?", (cutoff,))
        count = connection.execute(
            "SELECT COUNT(*) FROM rate_limits WHERE client_key = ? AND created_at > ?",
            (client_key, cutoff),
        ).fetchone()[0]
        if count >= limit:
            return False
        connection.execute(
            "INSERT INTO rate_limits (client_key, created_at) VALUES (?, ?)",
            (client_key, now),
        )
    return True
