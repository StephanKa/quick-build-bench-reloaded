from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from quickbench.db import (
    consume_rate_limit,
    get_job,
    get_run,
    get_shared_run,
    init_db,
    list_runs,
    public_result,
    recover_jobs,
    save_job,
    save_run,
    update_job,
)


def test_public_result_omits_profile_disassembly_and_large_time_traces() -> None:
    result = {
        "assembly": "assembly",
        "perf_annotation": "samples",
        "perf_disassembly": "disassembly",
        "compilers": [{"compiler": "clang-19", "time_trace": {"traceEvents": []}}],
        "benchmarks": [],
    }
    assert public_result(result) == {"compilers": [{"compiler": "clang-19"}], "benchmarks": []}


def test_run_results_persist_and_list(tmp_path: Path) -> None:
    database = str(tmp_path / "runs.sqlite3")
    init_db(database)
    options = {"compiler": "gcc-14", "standard": "c++20"}
    result = {"benchmarks": [{"name": "BM_Test", "cpu_time": 10.0}]}

    save_run(database, "run-id", "quick", "code", options, result, "compiler output")

    saved = get_run(database, "run-id")
    assert saved is not None
    assert saved["kind"] == "quick"
    assert saved["code"] == "code"
    assert saved["options"] == options
    assert saved["result"] == result
    assert saved["stdout"] == "compiler output"
    assert saved["created_at"]
    assert list_runs(database, "quick")[0]["id"] == "run-id"
    assert not list_runs(database, "build")
    assert get_shared_run(database, saved["share_token"]) == saved


def test_existing_runs_receive_share_tokens_during_migration(tmp_path: Path) -> None:
    database = str(tmp_path / "legacy.sqlite3")
    with sqlite3.connect(database) as connection:
        connection.execute("""
            CREATE TABLE runs (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, code TEXT NOT NULL,
                options_json TEXT NOT NULL, result_json TEXT NOT NULL,
                stdout TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
            )
            """)
        connection.execute(
            "INSERT INTO runs (id, kind, code, options_json, result_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("legacy", "quick", "source", "{}", "{}", "2026-01-01T00:00:00Z"),
        )

    init_db(database)

    saved = get_run(database, "legacy")
    assert saved is not None
    assert saved["share_token"]
    shared = get_shared_run(database, saved["share_token"])
    assert shared is not None
    assert shared["id"] == "legacy"


def test_jobs_persist_progress_results_and_restart_failures(tmp_path: Path) -> None:
    database = str(tmp_path / "jobs.sqlite3")
    init_db(database)
    save_job(database, "running", "running")
    update_job(database, "running", "running", progress="compile output")
    assert get_job(database, "running") == {"id": "running", "status": "running", "progress": "compile output"}

    update_job(database, "running", "done", result={"ok": True})
    assert get_job(database, "running") == {"id": "running", "status": "done", "result": {"ok": True}, "progress": "compile output"}

    save_job(database, "interrupted", "running")
    save_job(database, "fresh", "running")
    with sqlite3.connect(database) as connection:
        connection.execute("UPDATE jobs SET updated_at = datetime('now', '-2 hours') WHERE id = 'interrupted'")
    recover_jobs(database, stale_after_seconds=3600)
    interrupted = get_job(database, "interrupted")
    fresh = get_job(database, "fresh")
    assert interrupted is not None
    assert fresh is not None
    assert interrupted["error"] == "Application restarted before this job completed"
    assert fresh["status"] == "running"


def test_rate_limit_counts_requests_within_window(tmp_path: Path) -> None:
    database = str(tmp_path / "limits.sqlite3")
    init_db(database)
    assert consume_rate_limit(database, "127.0.0.1", 1, 60)
    assert not consume_rate_limit(database, "127.0.0.1", 1, 60)
    assert consume_rate_limit(database, "127.0.0.2", 1, 60)


def test_concurrent_run_writes_remain_persisted(tmp_path: Path) -> None:
    database = str(tmp_path / "concurrent.sqlite3")
    init_db(database)

    def save(index: int) -> None:
        save_run(database, f"run-{index}", "quick", f"code-{index}", {}, {"benchmarks": []}, "")

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(save, range(24)))

    runs = list_runs(database, "quick", limit=100)
    assert len(runs) == 24
    assert {run["id"] for run in runs} == {f"run-{index}" for index in range(24)}
